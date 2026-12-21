"""Prototype T13 (jetable) : lancer un processus sous jeton restreint à faible intégrité.

But : mesurer si le niveau B de `docs/securite/menaces.md` §9 (jeton restreint, lecture
limitée par SID) tient avec les bibliothèques du jeu, avant d'écrire T12. Tout passe par
`ctypes` sur `advapi32` et `kernel32` : ni administrateur ni dépendance (ADR-0003 n° 1).

Ce module regroupe ce qui sera réutilisé par T12 et T13 :
- SID : `sid_aleatoire`, `sid_utilisateur`, `sid_connexion` ;
- droits sur les fichiers : `accorder`, `retirer`, `etiqueter_faible` (ACE explicites, étiquette) ;
- jeton : `jeton_restreint` (`CreateRestrictedToken` puis intégrité faible) ;
- job : `creer_job` (arrêt à la fermeture, un processus, mémoire bornée, interface fermée) ;
- lancement : `lancer` (suspendu, tubes seuls hérités, sans processus enfant, rattaché au job) ;
- preuve : `preuve` (lue sur le processus réel, R-SEC-17).

Les erreurs Windows remontent en `OSError` avec le nom de l'appel fautif, pour que le
message M-NO-01 puisse nommer l'étape.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import msvcrt
import os
import secrets
import subprocess

advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

# -- constantes Windows (winnt.h, accctrl.h, processthreadsapi.h) ---------------------
SE_FILE_OBJECT = 1
DACL_SECURITY_INFORMATION = 0x4
LABEL_SECURITY_INFORMATION = 0x10
GRANT_ACCESS, REVOKE_ACCESS = 1, 4
NO_INHERITANCE, HERITAGE_COMPLET = 0, 3  # 3 = SUB_CONTAINERS_AND_OBJECTS_INHERIT
TRUSTEE_IS_SID, TRUSTEE_IS_UNKNOWN = 0, 0

#: lecture et exécution (FILE_GENERIC_READ | FILE_GENERIC_EXECUTE)
LECTURE = 0x1200A9
#: lecture, écriture, exécution, suppression (équivalent « Modifier » de l'Explorateur)
MODIFICATION = 0x1301BF
#: lister un dossier sans lire ses fichiers (FILE_LIST_DIRECTORY, TRAVERSE, attributs, SYNCHRONIZE)
LISTE = 0x1000A1

TOKEN_ASSIGN_PRIMARY, TOKEN_DUPLICATE, TOKEN_QUERY, TOKEN_ADJUST_DEFAULT = 0x1, 0x2, 0x8, 0x80
DISABLE_MAX_PRIVILEGE = 0x1
SE_GROUP_INTEGRITY = 0x20
TokenUser, TokenGroups, TokenPrivileges, TokenDefaultDacl = 1, 2, 3, 6
TokenRestrictedSids, TokenIntegrityLevel, TokenLogonSid = 11, 25, 28
SID_INTEGRITE_FAIBLE = "S-1-16-4096"
SID_USERS = "S-1-5-32-545"

CREATE_SUSPENDED = 0x4
CREATE_UNICODE_ENVIRONMENT = 0x400
EXTENDED_STARTUPINFO_PRESENT = 0x80000
#: aucune console : `CREATE_NO_WINDOW` en crée une cachée, donc un `conhost.exe` enfant, que le
#: job à un processus et la politique sans enfant refusent (le noyau meurt en 0xC0000142)
DETACHED_PROCESS = 0x8
STARTF_USESTDHANDLES = 0x100
HANDLE_FLAG_INHERIT = 0x1
PROC_THREAD_ATTRIBUTE_HANDLE_LIST = 0x20002
PROC_THREAD_ATTRIBUTE_CHILD_PROCESS_POLICY = 0x2000E
PROCESS_CREATION_CHILD_PROCESS_RESTRICTED = 0x1
ProcessChildProcessPolicy = 13

JobObjectBasicUIRestrictions, JobObjectExtendedLimitInformation = 4, 9
JOB_LIMIT_ACTIVE_PROCESS = 0x8
JOB_LIMIT_PROCESS_MEMORY = 0x100
JOB_LIMIT_DIE_ON_UNHANDLED_EXCEPTION = 0x400
JOB_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
#: bureau, affichage, arrêt de Windows, atomes, handles d'interface, presse-papiers, paramètres
UI_TOUT_FERME = 0xFF

WAIT_OBJECT_0, WAIT_TIMEOUT, INFINITE = 0, 0x102, 0xFFFFFFFF


# -- structures ------------------------------------------------------------------------
class TRUSTEE_W(ctypes.Structure):
    _fields_ = [("pMultipleTrustee", ctypes.c_void_p), ("MultipleTrusteeOperation", ctypes.c_int),
                ("TrusteeForm", ctypes.c_int), ("TrusteeType", ctypes.c_int), ("ptstrName", ctypes.c_void_p)]


class EXPLICIT_ACCESS_W(ctypes.Structure):
    _fields_ = [("grfAccessPermissions", wt.DWORD), ("grfAccessMode", ctypes.c_int),
                ("grfInheritance", wt.DWORD), ("Trustee", TRUSTEE_W)]


class SID_AND_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("Sid", ctypes.c_void_p), ("Attributes", wt.DWORD)]


class SECURITY_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("nLength", wt.DWORD), ("lpSecurityDescriptor", ctypes.c_void_p), ("bInheritHandle", wt.BOOL)]


class STARTUPINFOW(ctypes.Structure):
    _fields_ = [("cb", wt.DWORD), ("lpReserved", wt.LPWSTR), ("lpDesktop", wt.LPWSTR), ("lpTitle", wt.LPWSTR),
                ("dwX", wt.DWORD), ("dwY", wt.DWORD), ("dwXSize", wt.DWORD), ("dwYSize", wt.DWORD),
                ("dwXCountChars", wt.DWORD), ("dwYCountChars", wt.DWORD), ("dwFillAttribute", wt.DWORD),
                ("dwFlags", wt.DWORD), ("wShowWindow", wt.WORD), ("cbReserved2", wt.WORD),
                ("lpReserved2", ctypes.c_void_p), ("hStdInput", wt.HANDLE), ("hStdOutput", wt.HANDLE),
                ("hStdError", wt.HANDLE)]


class STARTUPINFOEXW(ctypes.Structure):
    _fields_ = [("StartupInfo", STARTUPINFOW), ("lpAttributeList", ctypes.c_void_p)]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [("hProcess", wt.HANDLE), ("hThread", wt.HANDLE), ("dwProcessId", wt.DWORD), ("dwThreadId", wt.DWORD)]


class IO_COUNTERS(ctypes.Structure):
    _fields_ = [(n, ctypes.c_ulonglong) for n in ("R", "W", "O", "RT", "WT", "OT")]


class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wt.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wt.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wt.DWORD), ("SchedulingClass", wt.DWORD)]


class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION), ("IoInfo", IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


# -- signatures (sans elles, ctypes tronque les pointeurs 64 bits) -----------------------
def _sig(dll, nom, res, *args):
    f = getattr(dll, nom)
    f.restype, f.argtypes = res, list(args)
    return f


PV, PPV = ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)
_ConvertStringSidToSidW = _sig(advapi32, "ConvertStringSidToSidW", wt.BOOL, wt.LPCWSTR, PPV)
_ConvertSidToStringSidW = _sig(advapi32, "ConvertSidToStringSidW", wt.BOOL, PV, ctypes.POINTER(wt.LPWSTR))
_GetLengthSid = _sig(advapi32, "GetLengthSid", wt.DWORD, PV)
_GetNamedSecurityInfoW = _sig(advapi32, "GetNamedSecurityInfoW", wt.DWORD, wt.LPCWSTR, ctypes.c_int, wt.DWORD,
                              PPV, PPV, PPV, PPV, PPV)
_SetNamedSecurityInfoW = _sig(advapi32, "SetNamedSecurityInfoW", wt.DWORD, wt.LPWSTR, ctypes.c_int, wt.DWORD,
                              PV, PV, PV, PV)
_SetEntriesInAclW = _sig(advapi32, "SetEntriesInAclW", wt.DWORD, wt.ULONG, ctypes.POINTER(EXPLICIT_ACCESS_W),
                         PV, PPV)
_ConvertSddl = _sig(advapi32, "ConvertStringSecurityDescriptorToSecurityDescriptorW", wt.BOOL, wt.LPCWSTR,
                    wt.DWORD, PPV, ctypes.POINTER(wt.ULONG))
_GetSecurityDescriptorSacl = _sig(advapi32, "GetSecurityDescriptorSacl", wt.BOOL, PV, ctypes.POINTER(wt.BOOL),
                                  PPV, ctypes.POINTER(wt.BOOL))
_GetSecurityDescriptorDacl = _sig(advapi32, "GetSecurityDescriptorDacl", wt.BOOL, PV, ctypes.POINTER(wt.BOOL),
                                  PPV, ctypes.POINTER(wt.BOOL))
_OpenProcessToken = _sig(advapi32, "OpenProcessToken", wt.BOOL, wt.HANDLE, wt.DWORD, ctypes.POINTER(wt.HANDLE))
_CreateRestrictedToken = _sig(advapi32, "CreateRestrictedToken", wt.BOOL, wt.HANDLE, wt.DWORD, wt.DWORD, PV,
                              wt.DWORD, PV, wt.DWORD, PV, ctypes.POINTER(wt.HANDLE))
_SetTokenInformation = _sig(advapi32, "SetTokenInformation", wt.BOOL, wt.HANDLE, ctypes.c_int, PV, wt.DWORD)
_GetTokenInformation = _sig(advapi32, "GetTokenInformation", wt.BOOL, wt.HANDLE, ctypes.c_int, PV, wt.DWORD,
                            ctypes.POINTER(wt.DWORD))
_GetSidSubAuthorityCount = _sig(advapi32, "GetSidSubAuthorityCount", ctypes.POINTER(ctypes.c_ubyte), PV)
_GetSidSubAuthority = _sig(advapi32, "GetSidSubAuthority", ctypes.POINTER(wt.DWORD), PV, wt.DWORD)
_CreateProcessAsUserW = _sig(advapi32, "CreateProcessAsUserW", wt.BOOL, wt.HANDLE, wt.LPCWSTR, wt.LPWSTR, PV, PV,
                             wt.BOOL, wt.DWORD, PV, wt.LPCWSTR, PV, ctypes.POINTER(PROCESS_INFORMATION))

_LocalFree = _sig(kernel32, "LocalFree", PV, PV)
_CloseHandle = _sig(kernel32, "CloseHandle", wt.BOOL, wt.HANDLE)
_GetCurrentProcess = _sig(kernel32, "GetCurrentProcess", wt.HANDLE)
_CreatePipe = _sig(kernel32, "CreatePipe", wt.BOOL, ctypes.POINTER(wt.HANDLE), ctypes.POINTER(wt.HANDLE),
                   ctypes.POINTER(SECURITY_ATTRIBUTES), wt.DWORD)
_SetHandleInformation = _sig(kernel32, "SetHandleInformation", wt.BOOL, wt.HANDLE, wt.DWORD, wt.DWORD)
_InitializeProcThreadAttributeList = _sig(kernel32, "InitializeProcThreadAttributeList", wt.BOOL, PV, wt.DWORD,
                                          wt.DWORD, ctypes.POINTER(ctypes.c_size_t))
_UpdateProcThreadAttribute = _sig(kernel32, "UpdateProcThreadAttribute", wt.BOOL, PV, wt.DWORD, ctypes.c_size_t,
                                  PV, ctypes.c_size_t, PV, PV)
_DeleteProcThreadAttributeList = _sig(kernel32, "DeleteProcThreadAttributeList", None, PV)
_CreateJobObjectW = _sig(kernel32, "CreateJobObjectW", wt.HANDLE, PV, wt.LPCWSTR)
_SetInformationJobObject = _sig(kernel32, "SetInformationJobObject", wt.BOOL, wt.HANDLE, ctypes.c_int, PV, wt.DWORD)
_QueryInformationJobObject = _sig(kernel32, "QueryInformationJobObject", wt.BOOL, wt.HANDLE, ctypes.c_int, PV,
                                  wt.DWORD, ctypes.POINTER(wt.DWORD))
_AssignProcessToJobObject = _sig(kernel32, "AssignProcessToJobObject", wt.BOOL, wt.HANDLE, wt.HANDLE)
_TerminateJobObject = _sig(kernel32, "TerminateJobObject", wt.BOOL, wt.HANDLE, wt.UINT)
_IsProcessInJob = _sig(kernel32, "IsProcessInJob", wt.BOOL, wt.HANDLE, wt.HANDLE, ctypes.POINTER(wt.BOOL))
_ResumeThread = _sig(kernel32, "ResumeThread", wt.DWORD, wt.HANDLE)
_WaitForSingleObject = _sig(kernel32, "WaitForSingleObject", wt.DWORD, wt.HANDLE, wt.DWORD)
_GetExitCodeProcess = _sig(kernel32, "GetExitCodeProcess", wt.BOOL, wt.HANDLE, ctypes.POINTER(wt.DWORD))
_GetProcessMitigationPolicy = _sig(kernel32, "GetProcessMitigationPolicy", wt.BOOL, wt.HANDLE, ctypes.c_int, PV,
                                   ctypes.c_size_t)


def _verifier(ok, appel: str) -> None:
    """Lève OSError avec le nom de l'appel Windows si `ok` est faux (BOOL Win32)."""
    if not ok:
        err = ctypes.get_last_error()
        raise OSError(err, f"{appel} : {ctypes.FormatError(err).strip()} (code {err})")


def _verifier_code(code: int, appel: str) -> None:
    """Même chose pour les fonctions qui renvoient directement un code d'erreur (0 = succès)."""
    if code:
        raise OSError(code, f"{appel} : {ctypes.FormatError(code).strip()} (code {code})")


# -- SID ---------------------------------------------------------------------------------
class Sid:
    """SID binaire alloué par Windows, libéré à la destruction ; `texte` garde sa forme lisible."""

    def __init__(self, texte: str):
        self.texte = texte
        self.ptr = ctypes.c_void_p()
        _verifier(_ConvertStringSidToSidW(texte, ctypes.byref(self.ptr)), f"ConvertStringSidToSid({texte})")

    def __del__(self):
        if getattr(self, "ptr", None) and self.ptr.value:
            _LocalFree(self.ptr)


def sid_aleatoire() -> str:
    """SID propre au jeu (autorité 9, « gestionnaire de ressources »), tiré au hasard.

    Il n'appartient à aucun compte : seules les ACE que le jeu pose le citent, et seul un
    jeton qui le porte comme SID restreignant en profite. Quatre sous-autorités de 32 bits
    rendent une collision avec un autre programme négligeable.
    """
    return "S-1-9-" + "-".join(str(secrets.randbits(32)) for _ in range(4))


def _sid_texte(ptr) -> str:
    texte = wt.LPWSTR()
    _verifier(_ConvertSidToStringSidW(ptr, ctypes.byref(texte)), "ConvertSidToStringSid")
    try:
        return texte.value
    finally:
        _LocalFree(texte)


def _info_jeton(jeton, classe: int) -> ctypes.Array:
    """Lit une information de jeton dans un tampon de la bonne taille."""
    taille = wt.DWORD()
    _GetTokenInformation(jeton, classe, None, 0, ctypes.byref(taille))
    tampon = ctypes.create_string_buffer(taille.value)
    _verifier(_GetTokenInformation(jeton, classe, tampon, taille, ctypes.byref(taille)), f"GetTokenInformation({classe})")
    return tampon


def _jeton_courant(droits: int) -> wt.HANDLE:
    jeton = wt.HANDLE()
    _verifier(_OpenProcessToken(_GetCurrentProcess(), droits, ctypes.byref(jeton)), "OpenProcessToken")
    return jeton


def _groupes(tampon) -> list[str]:
    """SID d'un TOKEN_GROUPS (DWORD GroupCount, puis tableau aligné de SID_AND_ATTRIBUTES)."""
    nombre = ctypes.cast(tampon, ctypes.POINTER(wt.DWORD))[0]
    decalage = ctypes.sizeof(ctypes.c_void_p)  # alignement du tableau après le compteur
    tableau = (SID_AND_ATTRIBUTES * nombre).from_buffer(tampon, decalage)
    return [_sid_texte(g.Sid) for g in tableau]


def sid_utilisateur() -> str:
    """SID du compte qui lance le serveur."""
    jeton = _jeton_courant(TOKEN_QUERY)
    try:
        tampon = _info_jeton(jeton, TokenUser)
        return _sid_texte(SID_AND_ATTRIBUTES.from_buffer(tampon).Sid)
    finally:
        _CloseHandle(jeton)


def sid_connexion() -> str:
    """SID de la session de connexion (S-1-5-5-…) : seul SID auquel le bureau est ouvert."""
    jeton = _jeton_courant(TOKEN_QUERY)
    try:
        return _groupes(_info_jeton(jeton, TokenLogonSid))[0]
    finally:
        _CloseHandle(jeton)


# -- droits sur les fichiers ---------------------------------------------------------------
def _modifier_dacl(chemin: str, sid: str, droits: int, mode: int, heritage: int) -> None:
    """Ajoute (GRANT) ou retire (REVOKE) les ACE d'un SID dans la DACL d'un fichier ou dossier.

    `SetNamedSecurityInfoW` propage elle-même une ACE héritable à toute l'arborescence : c'est
    l'étape longue sur `.venv/`. Les ACE héritées existantes sont conservées.
    """
    ancienne, sd = ctypes.c_void_p(), ctypes.c_void_p()
    _verifier_code(_GetNamedSecurityInfoW(chemin, SE_FILE_OBJECT, DACL_SECURITY_INFORMATION, None, None,
                                          ctypes.byref(ancienne), None, ctypes.byref(sd)), f"GetNamedSecurityInfo({chemin})")
    s = Sid(sid)
    acces = EXPLICIT_ACCESS_W(droits, mode, heritage, TRUSTEE_W(None, 0, TRUSTEE_IS_SID, TRUSTEE_IS_UNKNOWN, s.ptr))
    nouvelle = ctypes.c_void_p()
    try:
        _verifier_code(_SetEntriesInAclW(1, ctypes.byref(acces), ancienne, ctypes.byref(nouvelle)), "SetEntriesInAcl")
        _verifier_code(_SetNamedSecurityInfoW(chemin, SE_FILE_OBJECT, DACL_SECURITY_INFORMATION, None, None,
                                              nouvelle, None), f"SetNamedSecurityInfo({chemin})")
    finally:
        if nouvelle.value:
            _LocalFree(nouvelle)
        _LocalFree(sd)


def accorder(chemin, sid: str, droits: int = LECTURE, heritable: bool = True) -> None:
    """Donne `droits` à `sid` sur `chemin` ; héritable : tout ce qui est dessous (et sera créé) aussi."""
    _modifier_dacl(str(chemin), sid, droits, GRANT_ACCESS, HERITAGE_COMPLET if heritable else NO_INHERITANCE)


def retirer(chemin, sid: str) -> None:
    """Retire toutes les ACE explicites de `sid` sur `chemin` (et leurs copies héritées dessous)."""
    _modifier_dacl(str(chemin), sid, 0, REVOKE_ACCESS, NO_INHERITANCE)


def etiqueter_faible(chemin) -> None:
    """Pose l'étiquette d'intégrité faible héritable `S:(ML;OICI;NW;;;LW)` : un noyau à faible
    intégrité peut écrire dans ce dossier et ce qu'il contient, nulle part ailleurs (niveau A)."""
    sd, sacl = ctypes.c_void_p(), ctypes.c_void_p()
    present, defaut = wt.BOOL(), wt.BOOL()
    _verifier(_ConvertSddl("S:(ML;OICI;NW;;;LW)", 1, ctypes.byref(sd), None), "ConvertStringSecurityDescriptor")
    try:
        _verifier(_GetSecurityDescriptorSacl(sd, ctypes.byref(present), ctypes.byref(sacl), ctypes.byref(defaut)),
                  "GetSecurityDescriptorSacl")
        _verifier_code(_SetNamedSecurityInfoW(str(chemin), SE_FILE_OBJECT, LABEL_SECURITY_INFORMATION, None, None,
                                              None, sacl), f"SetNamedSecurityInfo(étiquette, {chemin})")
    finally:
        _LocalFree(sd)


# -- jeton ---------------------------------------------------------------------------------
def jeton_restreint(sids_restreignants: list[str], integrite_faible: bool = True,
                    dacl_par_defaut: str | None = None) -> wt.HANDLE:
    """Jeton primaire dérivé de celui du serveur, à passer à `lancer`.

    - `DISABLE_MAX_PRIVILEGE` : il ne reste que `SeChangeNotifyPrivilege` (traverser les dossiers) ;
    - SID restreignants : chaque accès doit être permis au compte **et** à l'un de ces SID ;
    - intégrité faible : aucune écriture sur un objet d'intégrité moyenne (défaut) ;
    - `dacl_par_defaut` (SDDL « D:… ») : DACL des objets que le processus crée sans en hériter une.
    Un jeton restreint dérivé du sien se passe à `CreateProcessAsUserW` sans privilège.
    """
    base = _jeton_courant(TOKEN_DUPLICATE | TOKEN_QUERY | TOKEN_ASSIGN_PRIMARY | TOKEN_ADJUST_DEFAULT)
    sids = [Sid(t) for t in sids_restreignants]
    tableau = (SID_AND_ATTRIBUTES * len(sids))(*[SID_AND_ATTRIBUTES(s.ptr, 0) for s in sids])
    jeton = wt.HANDLE()
    try:
        _verifier(_CreateRestrictedToken(base, DISABLE_MAX_PRIVILEGE, 0, None, 0, None, len(sids), tableau,
                                         ctypes.byref(jeton)), "CreateRestrictedToken")
    finally:
        _CloseHandle(base)
    if integrite_faible:
        faible = Sid(SID_INTEGRITE_FAIBLE)
        etiquette = SID_AND_ATTRIBUTES(faible.ptr, SE_GROUP_INTEGRITY)
        _verifier(_SetTokenInformation(jeton, TokenIntegrityLevel, ctypes.byref(etiquette),
                                       ctypes.sizeof(etiquette) + _GetLengthSid(faible.ptr)),
                  "SetTokenInformation(intégrité)")
    if dacl_par_defaut:
        sd, dacl = ctypes.c_void_p(), ctypes.c_void_p()
        present, defaut = wt.BOOL(), wt.BOOL()
        _verifier(_ConvertSddl(dacl_par_defaut, 1, ctypes.byref(sd), None), "ConvertStringSecurityDescriptor")
        try:
            _verifier(_GetSecurityDescriptorDacl(sd, ctypes.byref(present), ctypes.byref(dacl), ctypes.byref(defaut)),
                      "GetSecurityDescriptorDacl")
            _verifier(_SetTokenInformation(jeton, TokenDefaultDacl, ctypes.byref(dacl), ctypes.sizeof(dacl)),
                      "SetTokenInformation(DACL par défaut)")
        finally:
            _LocalFree(sd)
    return jeton


# -- job -------------------------------------------------------------------------------------
def creer_job(memoire_octets: int, processus: int = 1) -> wt.HANDLE:
    """Job Object du noyau : arrêt à la fermeture du handle (le serveur seul le garde), nombre de
    processus actifs borné, mémoire par processus bornée, interface fermée (R-SEC-19)."""
    job = _CreateJobObjectW(None, None)
    _verifier(job, "CreateJobObject")
    info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
    info.BasicLimitInformation.LimitFlags = (JOB_LIMIT_KILL_ON_JOB_CLOSE | JOB_LIMIT_ACTIVE_PROCESS
                                             | JOB_LIMIT_PROCESS_MEMORY | JOB_LIMIT_DIE_ON_UNHANDLED_EXCEPTION)
    info.BasicLimitInformation.ActiveProcessLimit = processus
    info.ProcessMemoryLimit = memoire_octets
    _verifier(_SetInformationJobObject(job, JobObjectExtendedLimitInformation, ctypes.byref(info),
                                       ctypes.sizeof(info)), "SetInformationJobObject(limites)")
    ui = wt.DWORD(UI_TOUT_FERME)
    _verifier(_SetInformationJobObject(job, JobObjectBasicUIRestrictions, ctypes.byref(ui), 4),
              "SetInformationJobObject(interface)")
    return job


def pic_memoire(job) -> int:
    """Pic de mémoire engagée d'un processus du job, en octets (pour régler le plafond)."""
    info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
    _verifier(_QueryInformationJobObject(job, JobObjectExtendedLimitInformation, ctypes.byref(info),
                                         ctypes.sizeof(info), None), "QueryInformationJobObject")
    return info.PeakProcessMemoryUsed


# -- lancement -------------------------------------------------------------------------------
class ProcessusConfine:
    """Équivalent minimal de `subprocess.Popen` pour un processus lancé par `lancer`.

    `stdin`, `stdout`, `stderr` sont des fichiers binaires sur les tubes ; `kill` arrête tout le
    job ; `fermer` libère les handles (fermer le job arrête le processus s'il vit encore).
    """

    def __init__(self, info: PROCESS_INFORMATION, job, stdin, stdout, stderr):
        self._processus, self._fil, self.pid, self.job = info.hProcess, info.hThread, info.dwProcessId, job
        self.stdin, self.stdout, self.stderr = stdin, stdout, stderr
        self.returncode: int | None = None

    @property
    def handle(self):
        """Handle Windows du processus (pour `preuve`)."""
        return self._processus

    def poll(self) -> int | None:
        """Code de sortie si le processus est fini, sinon None (comme `Popen.poll`)."""
        if self.returncode is None and _WaitForSingleObject(self._processus, 0) == WAIT_OBJECT_0:
            code = wt.DWORD()
            _verifier(_GetExitCodeProcess(self._processus, ctypes.byref(code)), "GetExitCodeProcess")
            self.returncode = code.value
        return self.returncode

    def wait(self, timeout: float | None = None) -> int:
        """Attend la fin ; lève `subprocess.TimeoutExpired` au-delà de `timeout` secondes."""
        delai = INFINITE if timeout is None else int(timeout * 1000)
        if _WaitForSingleObject(self._processus, delai) == WAIT_TIMEOUT:
            raise subprocess.TimeoutExpired("noyau confiné", timeout)
        return self.poll()

    def kill(self) -> None:
        """Arrête tout le job, donc le noyau et tout ce qu'il aurait lancé."""
        _TerminateJobObject(self.job, 1)

    def fermer(self) -> None:
        """Ferme tubes et handles ; fermer le job arrête le processus s'il vit encore."""
        for f in (self.stdin, self.stdout, self.stderr):
            try:
                f.close()
            except OSError:
                pass
        for h in (self._fil, self._processus, self.job):
            _CloseHandle(h)


def _tube(lecture_heritee: bool):
    """Tube anonyme dont seule l'extrémité destinée au noyau est héritable."""
    sa = SECURITY_ATTRIBUTES(ctypes.sizeof(SECURITY_ATTRIBUTES), None, True)
    lecture, ecriture = wt.HANDLE(), wt.HANDLE()
    _verifier(_CreatePipe(ctypes.byref(lecture), ctypes.byref(ecriture), ctypes.byref(sa), 0), "CreatePipe")
    garde = ecriture if lecture_heritee else lecture
    _verifier(_SetHandleInformation(garde, HANDLE_FLAG_INHERIT, 0), "SetHandleInformation")
    return lecture, ecriture


def _bloc_environnement(env: dict[str, str]) -> ctypes.Array:
    """Bloc d'environnement Unicode trié (ordre attendu par Windows), terminé par deux zéros."""
    texte = "".join(f"{k}={v}\0" for k, v in sorted(env.items(), key=lambda kv: kv[0].upper())) + "\0"
    return ctypes.create_unicode_buffer(texte, len(texte))


def lancer(executable: str, arguments: list[str], jeton, job, cwd: str, env: dict[str, str],
           sans_enfant: bool = True) -> ProcessusConfine:
    """Lance `executable` sous `jeton`, suspendu, puis le rattache à `job` avant de le reprendre.

    Rien ne s'exécute avant le rattachement : le processus ne peut pas échapper au job. Seuls
    les trois tubes sont hérités (`PROC_THREAD_ATTRIBUTE_HANDLE_LIST`) ; avec `sans_enfant`,
    Windows refuse toute création de processus par le noyau (politique fixée à la création).
    """
    e_lecture, e_ecriture = _tube(lecture_heritee=True)   # entrée du noyau
    s_lecture, s_ecriture = _tube(lecture_heritee=False)  # sortie du noyau (protocole)
    r_lecture, r_ecriture = _tube(lecture_heritee=False)  # erreurs du noyau
    herites = (wt.HANDLE * 3)(e_lecture, s_ecriture, r_ecriture)

    nb_attributs = 2 if sans_enfant else 1
    taille = ctypes.c_size_t()
    _InitializeProcThreadAttributeList(None, nb_attributs, 0, ctypes.byref(taille))
    attributs = ctypes.create_string_buffer(taille.value)
    _verifier(_InitializeProcThreadAttributeList(attributs, nb_attributs, 0, ctypes.byref(taille)),
              "InitializeProcThreadAttributeList")
    politique = wt.DWORD(PROCESS_CREATION_CHILD_PROCESS_RESTRICTED)
    try:
        _verifier(_UpdateProcThreadAttribute(attributs, 0, PROC_THREAD_ATTRIBUTE_HANDLE_LIST, herites,
                                             ctypes.sizeof(herites), None, None), "UpdateProcThreadAttribute(handles)")
        if sans_enfant:
            _verifier(_UpdateProcThreadAttribute(attributs, 0, PROC_THREAD_ATTRIBUTE_CHILD_PROCESS_POLICY,
                                                 ctypes.byref(politique), ctypes.sizeof(politique), None, None),
                      "UpdateProcThreadAttribute(sans processus enfant)")
        si = STARTUPINFOEXW()
        si.StartupInfo.cb = ctypes.sizeof(STARTUPINFOEXW)
        si.StartupInfo.dwFlags = STARTF_USESTDHANDLES
        si.StartupInfo.hStdInput, si.StartupInfo.hStdOutput, si.StartupInfo.hStdError = herites
        si.lpAttributeList = ctypes.cast(attributs, ctypes.c_void_p)
        ligne = ctypes.create_unicode_buffer(subprocess.list2cmdline([executable, *arguments]))
        info = PROCESS_INFORMATION()
        drapeaux = CREATE_SUSPENDED | DETACHED_PROCESS | EXTENDED_STARTUPINFO_PRESENT | CREATE_UNICODE_ENVIRONMENT
        _verifier(_CreateProcessAsUserW(jeton, executable, ligne, None, None, True, drapeaux,
                                        _bloc_environnement(env), cwd, ctypes.byref(si), ctypes.byref(info)),
                  "CreateProcessAsUser")
    finally:
        _DeleteProcThreadAttributeList(attributs)
        for h in herites:
            _CloseHandle(h)
    try:
        _verifier(_AssignProcessToJobObject(job, info.hProcess), "AssignProcessToJobObject")
    except OSError:
        kernel32.TerminateProcess(info.hProcess, 1)
        raise
    if _ResumeThread(info.hThread) == 0xFFFFFFFF:
        _verifier(False, "ResumeThread")
    ouvrir = lambda h, mode: os.fdopen(msvcrt.open_osfhandle(h.value, os.O_WRONLY if "w" in mode else os.O_RDONLY), mode)
    return ProcessusConfine(info, job, ouvrir(e_ecriture, "wb"), ouvrir(s_lecture, "rb"), ouvrir(r_lecture, "rb"))


# -- preuve --------------------------------------------------------------------------------
def preuve(processus: ProcessusConfine) -> dict:
    """Lit sur le processus réel ce qui fait le confinement (R-SEC-17) : intégrité, SID
    restreignants, privilèges restants, appartenance au job, politique sans processus enfant."""
    jeton = wt.HANDLE()
    _verifier(_OpenProcessToken(processus.handle, TOKEN_QUERY, ctypes.byref(jeton)), "OpenProcessToken(noyau)")
    try:
        etiquette = SID_AND_ATTRIBUTES.from_buffer(_info_jeton(jeton, TokenIntegrityLevel))
        n = _GetSidSubAuthorityCount(etiquette.Sid)[0]
        integrite = _GetSidSubAuthority(etiquette.Sid, n - 1)[0]
        restreignants = _groupes(_info_jeton(jeton, TokenRestrictedSids))
        privileges = ctypes.cast(_info_jeton(jeton, TokenPrivileges), ctypes.POINTER(wt.DWORD))[0]
    finally:
        _CloseHandle(jeton)
    dans_job = wt.BOOL()
    _verifier(_IsProcessInJob(processus.handle, processus.job, ctypes.byref(dans_job)), "IsProcessInJob")
    politique = wt.DWORD()
    _verifier(_GetProcessMitigationPolicy(processus.handle, ProcessChildProcessPolicy, ctypes.byref(politique), 4),
              "GetProcessMitigationPolicy")
    return {
        "integrite": integrite,  # 0x1000 = faible
        "sids_restreignants": restreignants,
        "privileges": privileges,  # 1 attendu : SeChangeNotifyPrivilege
        "dans_job": bool(dans_job.value),
        "sans_enfant": bool(politique.value & 1),
    }
