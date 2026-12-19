#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char* argv[]) {

    if (argc < 2) {
        puts(
            "Diga o que quer fazer:\n"
            "1. Executar Torx-Chat\n"
            "2. Executar Torx-Coder"
        );

        return 1;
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