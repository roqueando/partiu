# Plano: Partiu Professional

## Decisões confirmadas

| Tema | Decisão |
|------|---------|
| Instalação | Página "Edição" no instalador; padrão = `standard` (já implementado) |
| Dados | Banco separado: `partiu-professional.db` (padrão: `partiu.db`) |
| Origem dos dados | Começa do zero; sem importação da planilha |
| Primeira entrega | Workspace **Cadastros** + **Painel** |
| Modelo de referência | `DELLNI_Sistema_Projetos_Reparos_Orcamentos.xlsx` |

## Estado atual (etapa 1)

- `edition.txt` ao lado do executável define a edição (`get_edition()`).
- `get_database_file(data_dir, edition)` separa os bancos por edição.
- Título e barra lateral mostram "Professional" quando aplicável.
- Ainda não existe nenhuma tela ou entidade nova: a edição Professional abre a mesma interface.

## Workspaces (mapeados das abas da planilha)

| Workspace | Abas da planilha | Entrega |
|-----------|------------------|---------|
| **Painel** | PAINEL | Fase 1 (depende dos dados de Orçamentos, Projetos e OS) |
| **Cadastros** | CONFIG, CLIENTES, SERVICOS, MATERIAIS | Fase 1 |
| Projetos | PROJETOS, BOM_PROJ, CALC_DC_DC, CALC_INVERSOR | Fase 2 |
| Reparos | OS_REPAROS, ITENS_OS, CHECK_ELETRICA | Fase 2 |
| Orçamentos | ORCAMENTOS, ITENS_ORC, PROPOSTA | Fase 3 |

A navegação será uma barra lateral com um item por workspace, no lugar da lista atual
de Parts / Stock / Locations (que continuam na edição padrão).

## Modelo de dados (Fase 1)

Chaves e colunas seguem a planilha, para que o usuário reconheça os campos.

- **CONFIG**: parâmetro (texto, único), valor, descrição. Premissas: overhead (12%),
  contingência (5%), tributos (6%), margem alvo e desconto padrão.
- **CLIENTES**: `ID Cliente` (único e estável), tipo, nome/razão social, CPF/CNPJ,
  contato, e-mail, telefone, endereço, cidade/UF, CEP, condição de pagamento, observações.
- **SERVICOS**: `Código` (único), frente, categoria, serviço padrão, unidade,
  horas de referência, entregáveis.
- **MATERIAIS**: `ID Insumo` (único), categoria, descrição, MPN, unidade,
  custo unitário, fornecedor, link, data da cotação, estoque atual, estoque mínimo,
  localização, observações.

Regras: IDs são únicos e não mudam após criados; excluir um cadastro usado em
projetos/orçamentos deve ser bloqueado (a planilha não faz essa checagem).

## Painel (Fase 1)

Oito indicadores, com as mesmas regras de contagem da planilha:

| Indicador | Regra |
|-----------|-------|
| Orçamentos enviados | status = `Enviado` |
| Valor em propostas enviadas | soma do preço final, status = `Enviado` |
| Projetos em andamento | status = `Em desenvolvimento` ou `Em validação` |
| OS em aberto | status em `Recebido`, `Em diagnóstico`, `Aguardando aprovação`, `Aguardando peças`, `Em reparo`, `Em teste` |
| Orçamentos aprovados | status = `Aprovado` |
| Valor aprovado | soma do preço final, status = `Aprovado` |
| Projetos concluídos | status = `Concluído` |
| OS entregues | status = `Entregue` |

**Atenção:** sem os workspaces de Orçamentos, Projetos e Reparos, os indicadores
ficam zerados. Ver a pergunta em aberto abaixo.

## Fases

1. **Fundação**: shell de navegação por workspace, edição lendo banco próprio, tema visual.
2. **Cadastros**: CRUD de CONFIG, CLIENTES, SERVICOS, MATERIAIS, com busca e validação de IDs.
3. **Painel**: cards com os 8 indicadores e atualização ao trocar de workspace.
4. **Projetos e Reparos**: entidades, itens (BOM / ITENS_OS) e cálculo de custos.
5. **Orçamentos e Proposta**: composição de preço, validade e geração da proposta.
6. **Exportação**: exportar o banco profissional e, depois, relatórios em planilha/PDF.

## Perguntas em aberto

1. **Painel na Fase 1:** prefere mostrar os cards zerados até as próximas fases, ou
   antecipar Orçamentos (e Projetos/OS) para o Painel já ter dados?
2. **Cálculos automáticos:** os custos e preços (overhead, contingência, tributos e
   margem) devem ser recalculados pelo app da mesma forma que as fórmulas da planilha?
3. **Tema visual:** existe uma identidade da DELLNI (cores, logo) para o dashboard?
