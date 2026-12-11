#ifndef UNICODE
#define UNICODE
#endif
#define _UNICODE
#include <windows.h>
#include <stdio.h>

#ifndef YYB_URL
#define YYB_URL L"yybbridge://launch"
#endif

#ifndef YYB_TITLE
#define YYB_TITLE L"Application Treasure Wine 11"
#endif

static void log_status(const char *step, DWORD value) {
    WCHAR path[MAX_PATH];
    DWORD length = GetModuleFileNameW(NULL, path, MAX_PATH);
    if (!length || length + 5 > MAX_PATH) return;
    lstrcatW(path, L".log");
    HANDLE file = CreateFileW(path, FILE_APPEND_DATA, FILE_SHARE_READ, NULL,
                             OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) return;
    char message[96];
    int size = snprintf(message, sizeof(message), "%s %lu\r\n", step, (unsigned long)value);
    DWORD written;
    if (size > 0 && size < (int)sizeof(message))
        WriteFile(file, message, (DWORD)size, &written, NULL);
    CloseHandle(file);
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR command_line, int show) {
    (void)instance;
    (void)previous;
    (void)command_line;
    (void)show;

    STARTUPINFOW startup = {0};
    PROCESS_INFORMATION process = {0};
    WCHAR command[] = L"C:\\windows\\system32\\winebrowser.exe " YYB_URL;
    startup.cb = sizeof(startup);

    if (!CreateProcessW(NULL, command, NULL, NULL, FALSE, 0, NULL, NULL, &startup, &process)) {
        DWORD error = GetLastError();
        log_status("winebrowser start failed", error);
        MessageBoxW(NULL, L"Unable to open the Wine 11 bridge.", YYB_TITLE, MB_OK | MB_ICONERROR);
        return (int)error;
    }

    CloseHandle(process.hThread);
    DWORD status = WaitForSingleObject(process.hProcess, 10000);
    DWORD exit_code = 0;
    if (status == WAIT_OBJECT_0 && GetExitCodeProcess(process.hProcess, &exit_code)) {
        if (exit_code) log_status("winebrowser exit", exit_code);
    } else {
        log_status("winebrowser wait", status);
    }
    CloseHandle(process.hProcess);
    return (int)exit_code;
}
