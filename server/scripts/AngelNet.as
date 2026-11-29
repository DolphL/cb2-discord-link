// AngelNet: TCP for server scripts (CB2 Discord Link).
// Add it to server.cfg as "script scripts/AngelNet.as" BEFORE the gamemode script line,
// so the Net_* functions exist when Breach loads. AngelNet.dll goes next to main_server.exe.
const int STDCALL = 1;

int netlib = LoadLibrary("AngelNet.dll");

void OnInitialize() {
    print("AngelNet plugin v1.0 loaded");
    RegisterLibraryFunction("int Net_Open(const char, int)", GetProcAddress(netlib, "_Net_Open@8"), STDCALL);
    RegisterLibraryFunction("int Net_Pump(int)", GetProcAddress(netlib, "_Net_Pump@4"), STDCALL);
    RegisterLibraryFunction("int Net_Send(int, const char)", GetProcAddress(netlib, "_Net_Send@8"), STDCALL);
    RegisterLibraryFunction("int Net_Pending(int)", GetProcAddress(netlib, "_Net_Pending@4"), STDCALL);
    RegisterLibraryFunction("bool Net_HasLine(int)", GetProcAddress(netlib, "_Net_HasLine@4"), STDCALL);
    RegisterLibraryFunction("const char Net_ReadLine(int)", GetProcAddress(netlib, "_Net_ReadLine@4"), STDCALL);
    RegisterLibraryFunction("const char Net_Error(int)", GetProcAddress(netlib, "_Net_Error@4"), STDCALL);
    RegisterLibraryFunction("void Net_Close(int)", GetProcAddress(netlib, "_Net_Close@4"), STDCALL);
    RegisterLibraryFunction("void Net_CloseAll()", GetProcAddress(netlib, "_Net_CloseAll@0"), STDCALL);
}
