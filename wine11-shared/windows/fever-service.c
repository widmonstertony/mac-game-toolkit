#define _WIN32_WINNT 0x0601
#include <windows.h>
#include <tlhelp32.h>
#include <stdio.h>
#include <wchar.h>

static const WCHAR service_name[] = L"FeverGamesService";
static const WCHAR game_directory[] = L"C:\\FeverApps\\";

static BOOL wait_for_service(SC_HANDLE service, DWORD state, DWORD timeout)
{
    ULONGLONG deadline = GetTickCount64() + timeout;
    SERVICE_STATUS status;

    do {
        if (!QueryServiceStatus(service, &status)) return FALSE;
        if (status.dwCurrentState == state) return TRUE;
        if (status.dwCurrentState != SERVICE_START_PENDING && status.dwCurrentState != SERVICE_STOP_PENDING) {
            SetLastError(ERROR_SERVICE_CANNOT_ACCEPT_CTRL);
            return FALSE;
        }
        Sleep(200);
    } while (GetTickCount64() < deadline);
    SetLastError(ERROR_TIMEOUT);
    return FALSE;
}

static BOOL start_service(SC_HANDLE service)
{
    SERVICE_STATUS status;

    if (!QueryServiceStatus(service, &status)) return FALSE;
    if (status.dwCurrentState == SERVICE_START_PENDING) return wait_for_service(service, SERVICE_RUNNING, 30000);
    if (status.dwCurrentState == SERVICE_RUNNING) return TRUE;
    if (status.dwCurrentState == SERVICE_STOP_PENDING && !wait_for_service(service, SERVICE_STOPPED, 120000))
        return FALSE;
    if (!StartServiceW(service, 0, NULL) && GetLastError() != ERROR_SERVICE_ALREADY_RUNNING) return FALSE;
    return wait_for_service(service, SERVICE_RUNNING, 30000);
}

static BOOL configure_service(SC_HANDLE service)
{
    return ChangeServiceConfigW(service, SERVICE_NO_CHANGE, SERVICE_DEMAND_START, SERVICE_NO_CHANGE,
                                NULL, NULL, NULL, NULL, NULL, NULL, NULL);
}

/* Treat a failed snapshot as busy. Never stop the service based on missing data. */
static BOOL client_is_running(void)
{
    HANDLE snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    PROCESSENTRY32W process = {.dwSize = sizeof(process)};
    BOOL busy;

    if (snapshot == INVALID_HANDLE_VALUE) return TRUE;
    BOOL next = Process32FirstW(snapshot, &process);
    for (; next; next = Process32NextW(snapshot, &process)) {
        if (!_wcsicmp(process.szExeFile, L"FeverGamesInstaller.exe") ||
            !_wcsicmp(process.szExeFile, L"FeverGamesLauncher.exe") ||
            !_wcsicmp(process.szExeFile, L"Sky.exe")) break;

        HANDLE handle = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, process.th32ProcessID);
        if (handle) {
            WCHAR path[1024];
            DWORD length = ARRAYSIZE(path);
            BOOL in_game_directory = QueryFullProcessImageNameW(handle, 0, path, &length) &&
                !_wcsnicmp(path, game_directory, ARRAYSIZE(game_directory) - 1);
            CloseHandle(handle);
            if (in_game_directory) break;
        }
    }
    busy = next || GetLastError() != ERROR_NO_MORE_FILES;
    CloseHandle(snapshot);
    return busy;
}

static BOOL launch_client(BOOL sky)
{
    const WCHAR *directory = sky ? L"C:\\windows\\system32" : L"C:\\Program Files\\FeverGames";
    WCHAR fever_command[] = L"\"C:\\Program Files\\FeverGames\\FeverGamesLauncher.exe\"";
    WCHAR sky_command[] = L"\"C:\\windows\\system32\\start.exe\" \"fevergames://mygame/?gameId=63&autoRun=1\"";
    STARTUPINFOW startup = {.cb = sizeof(startup)};
    PROCESS_INFORMATION process;

    if (!CreateProcessW(NULL, sky ? sky_command : fever_command, NULL, NULL, FALSE, 0,
                        NULL, directory, &startup, &process)) return FALSE;
    CloseHandle(process.hThread);
    WaitForSingleObject(process.hProcess, 10000);
    CloseHandle(process.hProcess);
    return TRUE;
}

static BOOL lock_service(HANDLE mutex)
{
    DWORD result = WaitForSingleObject(mutex, 160000);
    return result == WAIT_OBJECT_0 || result == WAIT_ABANDONED;
}

int wmain(int argc, WCHAR **argv)
{
    if (argc != 2 || (wcscmp(argv[1], L"launcher") && wcscmp(argv[1], L"sky") && wcscmp(argv[1], L"idle")))
        return 2;

    HANDLE mutex = CreateMutexW(NULL, FALSE, L"Local\\YYBFeverServiceLifecycle");
    SC_HANDLE manager = OpenSCManagerW(NULL, NULL, SC_MANAGER_CONNECT);
    SC_HANDLE service = manager ? OpenServiceW(manager, service_name,
        SERVICE_CHANGE_CONFIG | SERVICE_START | SERVICE_STOP | SERVICE_QUERY_STATUS) : NULL;
    int result = 1;
    if (!mutex || !lock_service(mutex)) goto done;

    BOOL idle_only = !wcscmp(argv[1], L"idle");
    BOOL started = service && configure_service(service) && (idle_only || start_service(service));
    if (!started) fwprintf(stderr, L"Fever service preparation failed: %lu\n", GetLastError());
    else if (!idle_only) fwprintf(stderr, L"Fever service running before opening the client.\n");
    BOOL launched = idle_only || launch_client(!wcscmp(argv[1], L"sky"));
    if (!launched) fwprintf(stderr, L"Fever launcher failed: %lu\n", GetLastError());
    ReleaseMutex(mutex);
    if (!started) goto done;
    result = launched ? 0 : 1;

    /* Allow the bootstrap window to hand off to the launcher or game. */
    for (unsigned idle = 0; ; Sleep(1000)) {
        idle = client_is_running() ? 0 : idle + 1;
        if (idle < 5) continue;
        if (!lock_service(mutex)) break;
        if (client_is_running()) {
            idle = 0;
            ReleaseMutex(mutex);
            continue;
        }
        SERVICE_STATUS status;
        BOOL stopping = QueryServiceStatus(service, &status) &&
                        (status.dwCurrentState == SERVICE_STOPPED || status.dwCurrentState == SERVICE_STOP_PENDING ||
                         ControlService(service, SERVICE_CONTROL_STOP, &status) || GetLastError() == ERROR_SERVICE_NOT_ACTIVE);
        if (!stopping || !wait_for_service(service, SERVICE_STOPPED, 120000)) {
            fwprintf(stderr, L"Fever service did not stop: %lu\n", GetLastError());
            result = 1;
        } else {
            fwprintf(stderr, L"Fever service stopped after the launcher and game exited.\n");
        }
        ReleaseMutex(mutex);
        break;
    }

done:
    if (service) CloseServiceHandle(service);
    if (manager) CloseServiceHandle(manager);
    if (mutex) CloseHandle(mutex);
    return result;
}
