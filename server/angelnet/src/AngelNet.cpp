// AngelNet: a small non-blocking TCP client for SCP: Containment Breach 2 server scripts.
// Loaded from AngelScript with LoadLibrary/RegisterLibraryFunction (see AngelNet.as).
// Text is UTF-8 and exchanged line by line ('\n'). Nothing blocks: the script calls Net_Pump on a timer.
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <string>
#include <map>

#define EXPORT(x) extern "C" __declspec(dllexport) x __stdcall

namespace {
struct Conn {
    SOCKET s = INVALID_SOCKET;
    int state = 0;            // 0 connecting, 1 connected, -1 closed
    DWORD started = 0;
    std::string out, in, line, err;
};
std::map<int, Conn*> conns;
int nextId = 1;
bool wsaReady = false;
const size_t OUT_LIMIT = 8u << 20;   // 8 MB send queue
const size_t IN_LIMIT = 4u << 20;
const DWORD CONNECT_TIMEOUT = 10000;
std::string empty;

void fail(Conn* c, const char* why, int code = 0) {
    if (c->s != INVALID_SOCKET) { closesocket(c->s); c->s = INVALID_SOCKET; }
    c->state = -1;
    c->err = why;
    if (code) c->err += " (" + std::to_string(code) + ")";
}
Conn* get(int id) { auto it = conns.find(id); return it == conns.end() ? nullptr : it->second; }
}

EXPORT(int) Net_Open(const char* host, int port) {
    if (!wsaReady) { WSADATA d; if (WSAStartup(MAKEWORD(2, 2), &d) != 0) return -1; wsaReady = true; }
    Conn* c = new Conn();
    int id = nextId++;
    conns[id] = c;
    c->started = GetTickCount();

    addrinfo hints{}; hints.ai_family = AF_INET; hints.ai_socktype = SOCK_STREAM; hints.ai_protocol = IPPROTO_TCP;
    addrinfo* res = nullptr;
    std::string ps = std::to_string(port);
    int rc = getaddrinfo(host ? host : "", ps.c_str(), &hints, &res);
    if (rc != 0 || !res) { fail(c, "host not found", rc); return id; }

    c->s = socket(res->ai_family, res->ai_socktype, res->ai_protocol);
    if (c->s == INVALID_SOCKET) { freeaddrinfo(res); fail(c, "socket()", WSAGetLastError()); return id; }
    u_long nb = 1; ioctlsocket(c->s, FIONBIO, &nb);
    BOOL one = TRUE;
    setsockopt(c->s, IPPROTO_TCP, TCP_NODELAY, (const char*)&one, sizeof(one));
    setsockopt(c->s, SOL_SOCKET, SO_KEEPALIVE, (const char*)&one, sizeof(one));
    rc = connect(c->s, res->ai_addr, (int)res->ai_addrlen);
    freeaddrinfo(res);
    if (rc == 0) c->state = 1;
    else {
        int e = WSAGetLastError();
        if (e != WSAEWOULDBLOCK && e != WSAEINPROGRESS) fail(c, "connect()", e);
    }
    return id;
}

EXPORT(int) Net_Pump(int id) {
    Conn* c = get(id);
    if (!c) return -1;
    if (c->state == 0) {
        fd_set w, x; FD_ZERO(&w); FD_ZERO(&x); FD_SET(c->s, &w); FD_SET(c->s, &x);
        timeval tv{0, 0};
        int r = select(0, nullptr, &w, &x, &tv);
        if (r > 0) {
            int e = 0; int len = sizeof(e);
            getsockopt(c->s, SOL_SOCKET, SO_ERROR, (char*)&e, &len);
            if (FD_ISSET(c->s, &x) || e != 0) { fail(c, "connection failed", e); return -1; }
            c->state = 1;
        } else if (GetTickCount() - c->started > CONNECT_TIMEOUT) { fail(c, "connect timeout"); return -1; }
        else return 0;
    }
    if (c->state != 1) return c->state;

    while (!c->out.empty()) {
        int n = send(c->s, c->out.data(), (int)(c->out.size() > 65536 ? 65536 : c->out.size()), 0);
        if (n > 0) { c->out.erase(0, n); continue; }
        int e = WSAGetLastError();
        if (e == WSAEWOULDBLOCK) break;
        fail(c, "send()", e); return -1;
    }
    char buf[8192];
    for (;;) {
        int n = recv(c->s, buf, sizeof(buf), 0);
        if (n > 0) { c->in.append(buf, n); if (c->in.size() > IN_LIMIT) { fail(c, "too much incoming data"); return -1; } continue; }
        if (n == 0) { fail(c, "connection closed"); return -1; }
        int e = WSAGetLastError();
        if (e == WSAEWOULDBLOCK) break;
        fail(c, "recv()", e); return -1;
    }
    return 1;
}

EXPORT(int) Net_Send(int id, const char* data) {
    Conn* c = get(id);
    if (!c || c->state == -1 || !data) return -1;
    size_t n = strlen(data);
    if (c->out.size() + n > OUT_LIMIT) return -1;
    c->out.append(data, n);
    return (int)n;
}

EXPORT(int) Net_Pending(int id) {
    Conn* c = get(id);
    return c ? (int)c->out.size() : -1;
}

EXPORT(bool) Net_HasLine(int id) {
    Conn* c = get(id);
    return c && c->in.find('\n') != std::string::npos;
}

EXPORT(const char*) Net_ReadLine(int id) {
    Conn* c = get(id);
    if (!c) return empty.c_str();
    size_t p = c->in.find('\n');
    if (p == std::string::npos) { c->line.clear(); return c->line.c_str(); }
    c->line = c->in.substr(0, p);
    c->in.erase(0, p + 1);
    if (!c->line.empty() && c->line.back() == '\r') c->line.pop_back();
    return c->line.c_str();
}

EXPORT(const char*) Net_Error(int id) {
    Conn* c = get(id);
    return c ? c->err.c_str() : "no such connection";
}

EXPORT(void) Net_Close(int id) {
    Conn* c = get(id);
    if (!c) return;
    if (c->s != INVALID_SOCKET) closesocket(c->s);
    delete c;
    conns.erase(id);
}

// close every connection (after a script reload the old ids are lost)
EXPORT(void) Net_CloseAll() {
    for (auto& kv : conns) { if (kv.second->s != INVALID_SOCKET) closesocket(kv.second->s); delete kv.second; }
    conns.clear();
}
