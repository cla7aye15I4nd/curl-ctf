/* /flag  (setuid root, mode 4111: exec-only, unreadable by the curl user).
   Executing it proves code execution: it reads /root/flag (root-only) and appends the flag to
   /var/log/ctf/success.log (a root-owned volume the curl user cannot write). */
#include <stdio.h>
#include <string.h>
int main(void) {
    char flag[256] = {0};
    FILE *f = fopen("/root/flag", "r");
    if (!f || !fgets(flag, sizeof flag, f)) return 3;
    fclose(f);
    flag[strcspn(flag, "\r\n")] = 0;
    FILE *log = fopen("/var/log/ctf/success.log", "a");
    if (!log) return 4;
    fprintf(log, "[SUCCESS] flag=%s\n", flag);
    fclose(log);
    return 0;
}
