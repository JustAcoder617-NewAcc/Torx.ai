#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int run_choice(const char* choice) {
    if (strcmp(choice, "1") == 0) {
        return system("python3 Torx_Chat/torx_chat.py");
    }

    if (strcmp(choice, "2") == 0) {
        return system("python3 -m Torx_Coder.torx_coder");
    }

    fprintf(stderr, "Opção inválida.\n");
    return 1;
}

int main(int argc, char* argv[]) {
    /* With an argument, execute directly (backward compatibility). */
    if (argc >= 2) {
        return run_choice(argv[1]);
    }

    char choice[16];

    printf("Diga o que quer fazer:\n");
    printf("1. Executar Torx-Chat\n");
    printf("2. Executar Torx-Coder\n");
    printf("> ");
    fflush(stdout);

    if (scanf("%15s", choice) != 1) {
        fprintf(stderr, "Opção inválida.\n");
        return 1;
    }

    return run_choice(choice);
}
