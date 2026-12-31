#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv) {
    if (argc != 2 || !*argv[1] || strspn(argv[1], "0123456789") != strlen(argv[1])) {
        fputs("Expected seconds\n", stderr);
        return 2;
    }
    const long seconds = strtol(argv[1], NULL, 10);
    if (seconds > 86400) {
        fputs("Expected seconds\n", stderr);
        return 2;
    }
    printf("%ld:%02ld\n", seconds / 60, seconds % 60);
    return 0;
}
