#include <stdio.h>
#include <stdlib.h>
char *systen;
void saudacao();
char* getFrom();
int hasOllama();
int main(int argc, char *argv[]){
    #ifdef _WIN32
        systen="w";
    #endif
    #ifdef __linux__
        systen="l";
    #endif
    if(argc<2){
        saudacao();
    }
    if(argv[1]=="chat"){
        execute();
    }
}
void saudacao(){
    puts("Olá! Bem vindo ao Torx, seu Chatbot programador!\n");
    puts("Como o Torx é rodado localmente (e no futuro será online), certifique-se de que tenha o Ollama + modelo base desejado.");
    puts("Selecione uma opção:\n 1. Executar o Torx no modelo instalado\n2.Instalar o Torx + suas dependencias\n3. Configurar o modelo-base do Torx\n 4. Sair");
    int choice;
    scanf("%i", &choice);
    if(choice==1){
        execute();
    }
    if (choice==2)
    {
        //parado
    }
    if (choice==3){
        char modelo_atual=getFrom();
        if(modelo_atual==1){
            puts("Desculpe, ocorreu um erro ao tentar ver o modelo atual do Torx. Certifique-se de que o ModeFile dele esteja na pasta atual.");
            saudacao();
        }
        printf("O modelo atual do Torx é o %s", modelo_atual);

    }
    if (choice==4)
    {
        exit(0);
    }
    
}
void execute(void){
    system("ollama run Torx");
}
char* getFrom() {
    static char resultado[1024];
    char linha[1024];

    FILE *arquivo = fopen("ModelFile", "r");

    if (!arquivo) return 1;

    while (fgets(linha, sizeof(linha), arquivo)) {
        if (strncmp(linha, "FROM ", 5) == 0) {
            strcpy(resultado, linha + 5);
            resultado[strcspn(resultado, "\r\n")] = '\0';

            fclose(arquivo);
            return resultado;
        }
    }

    fclose(arquivo);
    return 1;
}
int hasOllama() {
    #ifdef _WIN32
        return system("ollama --version > NUL 2>&1") == 0;
    #else
        return system("ollama --version > /dev/null 2>&1") == 0;
    #endif
}