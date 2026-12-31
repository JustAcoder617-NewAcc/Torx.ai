#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>

/* system() devolve um status de wait(2), nao o codigo de saida do processo:
 * 256 equivale a "saiu com 1" e, truncado para 8 bits, viraria sucesso.
 */
static int exit_code_from_status(int status) {
    if (status == -1) {
        return 1;
    }

    if (WIFEXITED(status)) {
        return WEXITSTATUS(status);
    }

    if (WIFSIGNALED(status)) {
        return 128 + WTERMSIG(status);
    }

    return 1;
}

static int run_choice(const char* choice) {
    if (strcmp(choice, "1") == 0) {
        return exit_code_from_status(
            system("python3 Torx_Chat/torx_chat.py")
        );
    }

    if (strcmp(choice, "2") == 0) {
        return exit_code_from_status(
            system("python3 -m Torx_Coder.torx_coder")
        );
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

    if (fgets(choice, (int)sizeof choice, stdin) == NULL) {
        fprintf(stderr, "Opção inválida.\n");
        return 1;
    }

    choice[strcspn(choice, "\r\n")] = '\0';

    return run_choice(choice);
}
