# Regularization Workflow Lab

Projeto de estudo desenvolvido com assistência de IA.

Base para estudo, execução e modificação. Não é contribuição profissional, teste seletivo, software
de uma empresa específica nem implementação independente atribuída ao estudante.

## Problema
Simular um sistema interno de acompanhamento de pedidos fictícios. O motor
determinístico recomenda solicitar documentos ou encaminhar o caso a uma
revisão humana. A aprovação é um comando explícito, com revisão de versão e
registro de auditoria. Não há LLM nem automação jurídica real.

Todos os identificadores e documentos são inventados. Não insira dados
pessoais, documentos reais, documentos brasileiros oficiais ou informações
confidenciais. Os checklists são regras arbitrárias para ensinar programação,
não critérios legais.

## Como executar
Python 3.11+ recomendado, apenas biblioteca padrão (testado em Python 3.12).
Todos os comandos podem ser executados no terminal Linux/Windows:

```bash
python app.py --db demo.sqlite create FIC-001 registration
python app.py --db demo.sqlite evidence FIC-001 form
python app.py --db demo.sqlite evidence FIC-001 identity
python app.py --db demo.sqlite assess FIC-001
python app.py --db demo.sqlite approve FIC-001 --reviewer revisor-demo --version 2
python app.py --db demo.sqlite audit FIC-001
python -m unittest discover -s tests -v
```

Use um novo banco para repetir a sequência (sem se desfazer do histórico
no banco antigo). O código de saída 0 indica sucesso, 2 indica negativa
de regra de domínio. A aplicação imprime JSON.

## Arquitetura
- SQLite: tabelas de casos, evidências e eventos. Chaves primárias, estrangeiras
  e restrições de estado protegem a integridade.
- Funções de domínio: cadastro, adição idempotente de documento, avaliação,
  aprovação e histórico. Transações agrupam evento e mudança de estado.
- CLI: argumentos explícitos e respostas JSON; não depende de serviço externo.
- Testes de integração: subprocessos executam o mesmo entry point do usuário,
  com bancos locais temporários e sem chamadas à rede.

`BEGIN IMMEDIATE` serializa gravações no SQLite antes da leitura que valida
a mudança. `version` permite recusar aprovações de uma revisão desatualizada.
A ausência de duplicidade de evidência mantém a versão e os eventos estáveis.
O check de documentos completos não aprova sozinho. Consultas usam parâmetros
separados dos comandos SQL; isso reduz risco de injeção.

Limites: o nome do revisor é um identificador local fictício, não autenticação;
a trilha de eventos não é resistente a adulteração por quem edita o banco;
os documentos representam rótulos, não validação de arquivos reais.
Não há API remota, GUI, política real ou integração externa.

## Desafios de estudo (implemente e teste)
1. Acrescente uma rejeição humana com motivo, versão esperada e estado terminal.
2. Escreva um teste concorrente com dois subprocessos tentando aprovar o mesmo
   caso. Exija uma única aprovação.
3. Crie um painel resumido com número de casos pendentes por tipo e documentos
   em falta (pense em JOIN, GROUP BY e índices).
4. Projete uma interface de sugestão opcional com saídas JSON simuladas. Faça
   validação de esquema e recuse sugestões que tentem alterar o estado ou
   adicionar documentos. Mantenha as decisões autoritativas no motor existente.
5. Documente um bug encontrado, faça uma mudança real e explique a diferença
   em um commit. Só depois descreva o exercício como experiência de estudo.

## Perguntas para entrevista
- Por que uma checagem e gravação separadas podem falhar sob concorrência?
- O que aconteceria se a aprovação fosse baseada apenas no resultado da IA?
- Como implementar autenticação de revisores e auditoria resistente a alterações?
- Que testes identificariam regressões no controle de estado?

Não há dados sensíveis nem segredos no projeto. Publicação no GitHub ainda não
realizada; o pacote é privado para revisão.
