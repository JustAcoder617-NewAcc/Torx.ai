#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char* argv[]) {
    /* If argument provided, execute directly (backward compatibility) */
    if (argc >= 2) {
        if (strcmp(argv[1], "1") == 0) {
            return system("python3 Torx_Chat/torx_chat.py");
        } else if (strcmp(argv[1], "2") == 0) {
            return system("python3 -m Torx_Coder.torx_coder");
        } else {
            fprintf(stderr, "Opcao invalida.\n");
            return 1;
        }
    }

    if (strcmp(argv[1], "1") == 0) {

        return system("python3 Torx_Chat/torx_chat.py");

    } else if (strcmp(argv[1], "2") == 0) {

        return system("python3 -m Torx_Coder.torx_coder");

    } else {

        puts("Opção inválida.");
        return 1;
    }
}