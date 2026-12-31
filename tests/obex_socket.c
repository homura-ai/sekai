// Route obexd's RFCOMM connection over a test socketpair. All OBEX traffic
// and D-Bus handling stay in the distribution's unmodified BlueZ daemon.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <unistd.h>

#define real(fn) ((__typeof__(&fn))dlsym(RTLD_NEXT, #fn))

static int link_fd(int fd) {
    struct stat st;
    return !fstat(fd, &st) && S_ISSOCK(st.st_mode) &&
        (st.st_ino == strtoul(getenv("CLIENT_INO"), NULL, 10) ||
         st.st_ino == strtoul(getenv("SERVER_INO"), NULL, 10));
}

int socket(int family, int type, int protocol) {
    if (family == AF_BLUETOOTH && protocol == 3)
        return dup(atoi(getenv("CLIENT_FD")));
    return real(socket)(family, type, protocol);
}

int bind(int fd, const struct sockaddr *addr, socklen_t len) {
    return link_fd(fd) ? 0 : real(bind)(fd, addr, len);
}

int connect(int fd, const struct sockaddr *addr, socklen_t len) {
    return link_fd(fd) ? 0 : real(connect)(fd, addr, len);
}

int setsockopt(int fd, int level, int opt, const void *value, socklen_t len) {
    return link_fd(fd) ? 0 : real(setsockopt)(fd, level, opt, value, len);
}

int getsockopt(int fd, int level, int opt, void *value, socklen_t *len) {
    if (link_fd(fd) && level == SOL_SOCKET && (opt == SO_DOMAIN || opt == SO_PROTOCOL)) {
        *(int *)value = opt == SO_DOMAIN ? AF_BLUETOOTH : 3;
        return 0;
    }
    return real(getsockopt)(fd, level, opt, value, len);
}

static int address(struct sockaddr *addr, socklen_t *len, int peer) {
    unsigned char rc[] = {AF_BLUETOOTH, 0, 6, 5, 4, 3, 2, peer ? 1 : 2, 9, 0};
    memcpy(addr, rc, *len < sizeof(rc) ? *len : sizeof(rc));
    *len = sizeof(rc);
    return 0;
}

int getsockname(int fd, struct sockaddr *addr, socklen_t *len) {
    return link_fd(fd) ? address(addr, len, 0) : real(getsockname)(fd, addr, len);
}

int getpeername(int fd, struct sockaddr *addr, socklen_t *len) {
    return link_fd(fd) ? address(addr, len, 1) : real(getpeername)(fd, addr, len);
}
