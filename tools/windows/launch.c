/* Erdtree Garage.exe: starts the bundled Python on engine\er_app.py in its own window, with no console. GPL-3.0. */
#include <windows.h>
#include <wchar.h>

int WINAPI wWinMain(HINSTANCE i, HINSTANCE p, PWSTR args, int show) {
    static wchar_t here[MAX_PATH], data[MAX_PATH], logfile[MAX_PATH], cmd[4 * MAX_PATH], msg[2 * MAX_PATH];
    if (!GetModuleFileNameW(NULL, here, MAX_PATH)) return 1;
    *wcsrchr(here, L'\\') = 0;
    if (!GetEnvironmentVariableW(L"LOCALAPPDATA", data, MAX_PATH)) return 1;
    wcscat(data, L"\\ErdtreeGarage");
    CreateDirectoryW(data, NULL);
    swprintf(logfile, MAX_PATH, L"%ls\\ErdtreeGarage.log", data);
    wcscat(data, L"\\data");
    CreateDirectoryW(data, NULL);
    SetEnvironmentVariableW(L"SAVEGARAGE_DATA", data);
    SetEnvironmentVariableW(L"PYTHONDONTWRITEBYTECODE", L"1");

    SECURITY_ATTRIBUTES open = {sizeof open, NULL, TRUE};
    HANDLE log = CreateFileW(logfile, GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ, &open, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    STARTUPINFOW si = {sizeof si};
    si.dwFlags = STARTF_USESTDHANDLES;
    si.hStdOutput = si.hStdError = log;
    si.hStdInput = CreateFileW(L"NUL", GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, &open, OPEN_EXISTING, 0, NULL);
    PROCESS_INFORMATION pi;
    swprintf(cmd, 4 * MAX_PATH, L"\"%ls\\python\\pythonw.exe\" \"%ls\\engine\\er_app.py\" --window %ls", here, here, args);
    DWORD code = 1;
    if (CreateProcessW(NULL, cmd, NULL, NULL, TRUE, CREATE_NO_WINDOW, NULL, here, &si, &pi)) {
        WaitForSingleObject(pi.hProcess, INFINITE);
        GetExitCodeProcess(pi.hProcess, &code);
    }
    if (code) {
        swprintf(msg, 2 * MAX_PATH, L"Erdtree Garage could not start. Unzip the whole folder first. If it still fails, send this file:\n%ls", logfile);
        MessageBoxW(NULL, msg, L"Erdtree Garage", MB_ICONERROR);
    }
    return (int)code;
}
