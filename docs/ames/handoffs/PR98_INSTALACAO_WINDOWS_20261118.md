# Handoff mestre de transferência

**01/12/2026 · Central A-MES · PR #98 aberta em rascunho**

Comece pela [Issue #99](https://github.com/pedrokam700/Central-de-Controle-/issues/99), leia o `AGENTS.md` da branch `work/ames-windows-installation-20261118` e confira o [HEAD da PR #98](https://github.com/pedrokam700/Central-de-Controle-/pull/98) ao vivo. A base da PR na transferência era `52efc38182401e708dd9f80c6c57a27e7b8726ab` (PR #97). A continuidade parte dessa branch e dos commits preservados. A main antiga 0.5.39 pertence a outra etapa da linhagem. O histórico técnico anterior continua na segunda parte deste arquivo.

## Reuso e retomada contextual · 02/12/2026

A base de produto é 88bc33ea012a0da5619ac417e91d59360f17886f. Os prints de 11h09–11h12 mostraram 693 componentes físicos, 539 de primeiro uso, 154 de segundo+ uso, 154 com histórico de falha e zero com mesma falha. São contagens da leitura exibida, sem recontagem física na candidata. Nos três exports disponíveis, o agrupamento/detalhe da 3028, a seleção de uma linha da 2114 e os registros da 2114 são fontes distintas. Código igual no histórico da mesma PCBA pode repetir a ocorrência atual. Os exemplos servem para validar identidade e classificação sem publicar registros individuais. [Especificação](https://github.com/pedrokam700/Central-de-Controle-/issues/99#issuecomment-7348550475) · [RED publicado](https://github.com/pedrokam700/Central-de-Controle-/issues/99#issuecomment-7348766205)

- O painel conta uma unidade por Material SN + tipo em cada indicador. Um único vínculo anterior com código igual ou alias formal é suficiente para a correspondência histórica. Uma linha sem horário em vínculo anterior entra na correspondência com ordem indeterminada. Os indicadores separam correspondência, anterioridade comprovada e mesma família. A presença durante a falha anterior exige evidência do intervalo. Hist Seq pode provar anterioridade somente na mesma PCBA com âncora identificada; possível espelho, horário futuro e identidade conflitante não alimentam o indicador.
- Python e JavaScript leem a mesma configuração de Airtightness. JG05-FS08 e JG05-FS06 são subtipos distintos da mesma família. Descrições explícitas de estanqueidade precedem palavras genéricas de componente. USB de carregamento, bateria e NFC conservam suas famílias. Os registros brutos, multiplicidades e vínculos da 3074/2114 permanecem auditáveis. A conclusão não implica causalidade.
- Rastreabilidade usa a mesma seleção comprovada da 3028, com origem, linha, snapshot, janela, modo, opção 3012 e filtros. A 2114 grava cada resposta confirmada em SQLite para reaproveitar PCBAs após interrupção. A 3022 guarda recibos separados da resposta MES íntegra e da projeção por ocorrência. Retoma as projeções sem recibo e consulta o MES quando falta resposta válida. Projeções antigas sem o identificador da ocorrência podem ser reaplicadas localmente a partir da resposta íntegra. A 3012 usa o cache de intervalos por SN e reserva o eventual limite a PCBAs com lacunas. Fontes preservadas, pendentes, parciais e indisponíveis ficam explícitas no encerramento. Uma lacuna sem quantificação fica indeterminada. Os checkboxes permanentes saíram. A ação contextual aparece para seleção compatível com o recibo, inclusive após reabrir a tela com o agente conectado.
- A prova física ainda exige conferir o novo painel e interromper/retomar deliberadamente um lote supervisionado, com evidência do que já estava salvo. Os prints anteriores não provam qual PCBAs/janelas estavam faltando nos jobs exibidos nem o SHA da estação. Nenhum dado operacional ou print foi colocado no GitHub.


## Reprovação física de 02/12/2026 · Coleta 3028 e extrações salvas

A janela física foi 01/12 07h → 02/12 07h, São Paulo. O recibo das 07h23 confirma **1/3 linhas salvas**. L1 snapshot 33/r1: 64 no agrupamento, 64 ocorrências, 63 PCBAs distintas, Quantity e unidades defeituosas indisponíveis. L2 e L3 foram recusadas na releitura de grouped página 1. Às 07h53 houve nova recusa das duas, com indicação de 12% em job encerrado. Falta prova de qual ação iniciou esse job e do SHA em execução. As 109 ocorrências pertenciam à leitura do painel. A saúde informava 0/3 frescas, fila vazia, sincronização concluída e nenhuma divergência de publicação/leitura de origem exibida. A última revisão enviada L1 32/r1 e a local 33/r1 são evidências distintas. [Relato físico minimizado](https://github.com/pedrokam700/Central-de-Controle-/issues/99#issuecomment-7343204615)

O [RED 479c30c7](https://github.com/pedrokam700/Central-de-Controle-/commit/479c30c7) mostra que a comparação de todos os campos do agrupamento recusava uma resposta de página única quando só mudava o comentário. O cabeçalho dos exports nativos anteriores registra Defect Code, Repair Comment e Qty como colunas de agrupamento. O campo alterado no posto em 02/12 continua desconhecido. Atualização legítima, mudança de chave/quantidade, resposta residual e escopo incorreto continuam hipóteses distintas. [Resultados RED](https://github.com/pedrokam700/Central-de-Controle-/issues/99#issuecomment-7343276866)

A V0.5.20 é a referência histórica de coleta serial de três linhas. O identificador publicado para ela não resolve a um objeto Git. O leitor acessível em 61a3de7 usa a resposta do resumo como catálogo de produtos e o caminho de apresentação seleciona a primeira linha. No Chromium, o código congelado desse caminho de apresentação (SYNC_VISIBLE_JS) só requisita detalhe quando o resumo retorna uma linha. Com dois modelos no controle L3, a seleção focou a primeira linha e exibiu a primeira página com 20 registros. A leitura integral da mesma fixture preservou os 35 registros, em dois modelos. Esse ensaio compara a rota de apresentação e a coleta integral.

O leitor monta uma população por grade a partir de respostas ExtJS. Em cada página confirma filtros enviados, número da página, total da operação e estado da grade. As quatro populações ficam separadas. A releitura em ordem inversa verifica consistência sem pressupor snapshot atômico entre endpoints. No agrupamento de página única, uma edição apenas em Repair Comment permite preservar integralmente a primeira resposta quando todos os outros campos, incluindo código, quantidade por bucket e multiplicidade, permanecem iguais. Para agrupamentos paginados e detalhes, qualquer mudança de conteúdo impede publicação. Falha de escopo, página incompleta ou repetida e dado contraditório seguem bloqueados. A coleta permanece serial, com uma retomada limitada e sem recapturar linhas salvas. A divergência lista somente nomes técnicos de campos aprovados. Os valores e registros ficam no posto.

No replay de 245 ocorrências com variação de comentário, a referência repetiu a linha e fez 64 requisições sem gravar snapshot. O leitor novo fez 32 e gravou uma revisão com as 245 ocorrências e o agrupamento original. Cinco medições após aquecimento deram medianas locais de 1.069 ms e 529 ms. A diferença mede o retrabalho evitado na fixture. A latência do MES e o ganho na fábrica continuam sem medida.

O seletor de **Extrações salvas** fica no Monitoramento e acompanha a linha selecionada. Datas inicial/final, Hoje, Último dia produtivo e coleta explícita mantêm ações próprias. A lista abre revisões locais e compartilhadas pela janela original, origem, instante de coleta e snapshot/revisão. Rejeita payload de outra identidade. Publicadores com o mesmo source_id exigem seleção explícita de extração. As opções distinguem SQLite deste posto, cópia com índice compartilhado e origem remota, com aviso quando falta nome de posto. A regressão de descoberta vem do fechamento da escolha em fca0608c, da lista antiga só na Base e da troca da Base pelo detalhe de uma janela no modo histórico. O estado terminal da 3028 mostra erro ou linhas salvas/pendentes. O botão de recoleta saiu inclusive do diagnóstico. A recuperação de componente por PCBA continua disponível.

Para a próxima prova física autorizada, conferir SHA da interface e SHA/PID/instância do agente. Executar uma única coleta de fechamento 07h→07h das três linhas e conservar o recibo minimizado (job, contagens por grade, páginas, causas e revisão). Se houver divergência, os nomes técnicos dos campos orientam o próximo diagnóstico. Abrir uma revisão local e uma compartilhada do mesmo período e consultar o Histórico de um componente conhecido. A homologação física permanece pendente. O workflow Windows executa a candidata no runner isolado e publica somente evidências nesta etapa. A distribuição do ZIP de operador exige autorização apartada.

## Recuperação da coleta 3028 em 01/12/2026

A base imutável do Histórico do componente é [cd5b4bc1](https://github.com/pedrokam700/Central-de-Controle-/commit/cd5b4bc15a187dead16c1a1b623d78b71dd84fb6). O [RED abbb44d7](https://github.com/pedrokam700/Central-de-Controle-/commit/abbb44d7b7352472799d6e99c9b16700e840bbe3) reproduz três defeitos anteriores ao ajuste: a restauração disparava consultas sem linha/período, uma captura com parâmetros verificáveis apenas no proxy passava e uma resposta indisponível isolada deixava a linha pendente sem recuperação automática. O [checkpoint RED](https://github.com/pedrokam700/Central-de-Controle-/issues/99#issuecomment-7324399613) registra as falhas antes da implementação.

A constatação física histórica mais antiga no repositório é o handoff V0.5.20 com coleta serial de três linhas. O identificador publicado ali não resolve a um objeto Git. O código rastreável `61a3de7` usa modelos do resumo e inclui uma rota que seleciona uma linha de resumo para `View`. Seu sucesso dependia da cobertura daquele resumo. `79de999a` adicionou a confirmação pela seleção nativa quando as populações divergiam, `7ae90c5c` isolou linhas e transações, e `638819e` manteve a seleção como testemunha no fallback por fatia. A recusa observada no posto cita literalmente esse último ramo. `fcf7a73` passou a ler as quatro grades no período integral, com Prod Model vazio nas grades de falhas. `217f9aad` acrescentou a verificação temporal por Defect Time e `cd5b4bc1` preservou essa coleta e acrescentou o histórico de componente. O print da recusa localiza a lógica de origem do texto. O PID e o SHA em execução no posto ainda precisam de comprovação.

| Indício | Evidência e limite |
|---|---|
| L2 14h–15h, 330 produzidas e 10 unidades defeituosas | O MES nativo anunciou 15 no agrupamento e 25 no detalhe. A primeira página tem 20 registros, inclusive três conjuntos triplicados. L2 11h–12h teve 204, 4, 7 e 9, respectivamente. O replay reproduz as duas populações e a ordem normal e inversa de páginas. A segunda página do MES real segue sem evidência. |
| L1 snapshot 26 compartilhado, 84 produzidas e 100 ocorrências | Unidades e ocorrências pertencem a populações diferentes. A origem compartilhada e o recibo antigo do snapshot 21 não comprovam execução local recente. |
| L3 snapshots 27 e 28, 1.370 produzidas, FPY 99,71%, quatro e 78 ocorrências | O export com quatro detalhes corrobora os indicadores em uma leitura. Falta ligá-lo ao snapshot 27 ou confirmar a população nativa do snapshot 28. O recibo dos snapshots 21/22 não comprova a atualização 28. |
| Export anormal após a coleta | Os valores reportados de classificação e agrupamento carecem de escopo comprovado. O replay demonstrou uma rota de restauração sem filtros; não há prova de que ela causou aquele export nem de que o SQLite o recebeu. |
| Aviso de requisição interrompida e conflito da história compartilhada | O primeiro pode decorrer da vida útil ou prazo da requisição HTTP. As regras que protegem cabeçalhos legados permanecem ativas. Falta um recibo novo do posto para estabelecer se havia job antigo, processo antigo, frontend divergente ou apenas material histórico. |

O adaptador exige escopo na operação ou na requisição nativa, usa os parâmetros explícitos em cada página e rejeita contradições com linha, período, paginação e filtros. Restaura os parâmetros anteriores e só recarrega as grades quando as quatro formam um escopo anterior demonstrável. O banco recebe exclusivamente as capturas de ida validadas. Duas leituras integrais preservam a comparação por multiconjunto, inclusive repetições legítimas dentro da página. A comparação rejeita respostas estáveis de escopo contraditório e páginas truncadas; não atesta por si só a população no servidor físico.

Uma interrupção transitória da resposta ou instabilidade da leitura recebe uma tentativa adicional, depois das demais linhas. Erro estrutural, erro de persistência ou perda de sessão segue seu tratamento de falha. No ensaio SQLite, a ordem L1 → L2 → L3 → L2 gravou três snapshots, um por linha. O diagnóstico avançado mantém a retomada seletiva para pendências comprovadas. A operação normal não exige repetição manual e o Histórico do componente conserva sua recuperação própria por PCBA.

O agente iniciado verifica os bytes do módulo 3028, do agente, do coletor histórico e dos entrypoints contra o inventário do ZIP. Para as funções da coleta, compara também o código em memória com a compilação daqueles bytes no boot. Publica SHA, PID, instância, início e hash do código ExtJS disparado na capacidade local autenticada. A interface usa o SHA gravado no próprio módulo carregado, separado do manifesto servido. O recibo liga job, instância, origem, período, linha, snapshot, revisão e hash. Recibo de outra instância segue legível como histórico; sua revisão fica fora da seleção automática. O diagnóstico original de conflito de sincronização continua ativo.

O teste de 245 ocorrências e páginas de 20 preserva 26 requisições de detalhe nas duas leituras. As três outras grades da fixture somam seis requisições. A restauração sem escopo da base acrescentava quatro; o ajuste mantém as 32 requisições comprovadas. Os jobs medem requisições, ida, contraprova, restauração, captura, persistência e cálculo do recibo por fase. O ganho físico ainda não foi medido; a releitura integral permanece no caminho crítico como prova de estabilidade e o navegador continua serial.

Para a etapa supervisionada, a entrada inicial é `00_CONFERIR_ATUALIZACAO.bat`. Se só for preciso esclarecer a identidade do agente instalado, basta o resultado de identificação, o PID quando único e o SHA-256 do coletor em disco quando disponível. Esse hash não substitui a identidade da instância carregada. Sem identificação segura e backup verificado, o procedimento para. Uma coleta completa no posto, quando autorizada, deve comprovar as três linhas e ligar o recibo aos cartões e às consultas nativas da mesma janela. Em seguida, validar o Histórico de um componente conhecido. A homologação física continua pendente.

## Histórico do componente na Consulta por SN

A implementação parte da candidata 3028 `217f9aad37276697ec9afdc08573d2867acbfadd`, mantida como referência independente. A aba **Histórico do componente** envia o SN exato ao mesmo endpoint autenticado da Consulta por SN. Reutiliza o leitor 3074 e os intervalos físicos existentes. O agente consulta as PCBAs confirmadas na 2114 sem entrar na composição de cada placa. A consulta padrão de PCBA mantém seu fluxo.

Cada resposta 2114 confirmada é gravada no job local antes da próxima placa. Repetir o mesmo SN após uma interrupção ou usar **Retomar pendências** recupera só placas e fontes ainda pendentes. Preserva os ciclos de retorno à mesma PCBA, incluindo as ocorrências antes, durante e após a montagem e as de horário indeterminado. Recorrência exige o mesmo modo de falha em placas distintas, dentro de vínculos comprovados. O vínculo temporal preserva a hipótese de causa em aberto. Uma leitura 2114 vazia comprovada aparece separada de grade parcial ou indisponível.

O modo usa o posto retornado pela 2114. Só a opção de complementar reparos pode acionar 3012 ao vivo e apenas para PCBAs vinculadas com ocorrências identificáveis sem detalhe local suficiente. A 3022 permanece disponível na consulta padrão da PCBA. Os detalhes 3012 são candidatos por PCBA, código e instante exato, rejeitam horários empatados entre ocorrências e ficam em linhas próprias. O botão de recuperação não aciona nova leitura para placas concluídas. As proteções nativas de paginação da 3074 e da 2114 podem retornar cobertura parcial quando o escopo das páginas não puder ser confirmado.

As regressões usam SQLite descartável e 31 PCBAs com 32 ciclos. Cobrem interrupção após gravação, recuperação seletiva, página estrangeira, ausência confirmada, conflitos de vínculo, recorrência e renderização além da placa 25. A nova funcionalidade permanece pendente de teste real no posto. A Issue #99 registra o SHA e a qualificação aplicável.

## Revisão dirigida das evidências de 01/12

| Janela nativa, hora de São Paulo | Quantity | Unidades defeituosas | FPY e Check FPY | Agrupamento | Detalhe |
|---|---:|---:|---:|---:|---|
| L2, 30/11, 14h–15h | 330 | 10 | 96,97% | 15, dos quais 5 em XF002 | 25 anunciados. Dois exports repetiram a primeira página de 20, com 14 linhas distintas pelos campos exportados e três conjuntos triplicados. O conteúdo dos cinco registros da segunda página permanece desconhecido. |
| L2, 30/11, 11h–12h | 204 | 4 | 98,04% | 7, dos quais 3 em XF002 | 9 exportados, sete distintos e um conjunto triplicado. |

O coletor reportado no posto, 638819e, recusou uma fatia cujo agrupamento divergia do detalhe e cuja seleção de resumo não confirmou a população. A leitura integral introduzida em fcf7a73 elimina essa dependência. Em Chromium sintético, a base fcf7a73 já aceitou 20+5, 15 agrupados e os triplicados legítimos. A fixture confere quantidade e taxas do resumo, agrupamento, detalhes, PCBAs distintas, chaves das ocorrências no SQLite, revisão imutável após retificação e filtro da interface. Somente dados sintéticos integram os testes. [Evidência física minimizada](https://github.com/pedrokam700/Central-de-Controle-/issues/99#issuecomment-7313870602)

O [RED 5ca25dd8](https://github.com/pedrokam700/Central-de-Controle-/commit/5ca25dd8b567e72cea0c57bd5c0f09b615b0d075) comprova uma falha separada. Duas leituras iguais com parâmetros, linha, modelo e paginação corretos aceitavam uma ocorrência da mesma linha com horário comprovadamente do dia anterior. A nova verificação em `_checked_capture` usa a janela nativa em horas e confronta `Defect Time` com `Time Zone` após conversão para America/Sao_Paulo. Se houver contradição, a linha não produz snapshot e segue o fluxo de recuperação parcial. Horários ausentes, sem offset, inválidos ou internamente discordantes ficam com comprovação temporal pendente. Hora de recebimento, hora de reparo e igualdade exata com o limite final não motivam rejeição. Os testes cobrem meia-noite, arredondamento nativo, segunda página truncada, página repetida, outra linha e divergência entre leituras. O replay roda também sobre o ZIP extraído no Windows LAB. [Registro do RED](https://github.com/pedrokam700/Central-de-Controle-/issues/99#issuecomment-7315597336)

O resumo nativo anexado da L3 coincide com 1370 unidades, quatro defeituosas e 99,71%. Os anexos não vinculam esse resumo ao snapshot 27. Para a L1, não há resumo correspondente a 84 unidades nem recibo/revisão que identifique a origem, janela e cobertura das 100 ocorrências. O export canônico usa o FPY fornecido quando há uma única linha de métricas aplicável e mantém o número de ocorrências separado. A regressão sintética preserva 84, 100 e FPY indisponível. Ela também comprova que um recibo local de L1/L3 abre os snapshots locais exatos, deixa a L2 pendente sem revisão válida e sinaliza a falta da revisão local sem substituí-la pela compartilhada de mesmo número. Não há causa comprovada para o que a tela da L1 apresentou no posto.

A próxima etapa operacional é a conferência assistida do pacote qualificado em pasta nova e curta pelo `00_CONFERIR_ATUALIZACAO.bat`. Após identificação da instalação e aprovação do backup C0, confirmar a troca antes de executar `01_TROCAR.bat`. No piloto autorizado, comparar o recibo por linha com origem, período, snapshot, revisão e contagens da L2, mantendo as revisões de L1/L3. Um recibo minimizado da L1 com os mesmos campos e disponibilidade de FPY é suficiente para continuar a investigação se a divergência persistir. A homologação física permanece **PENDENTE**. A Issue #99 registra o SHA qualificado, a CI e o download aplicável.

## Estado na transferência

| Estado | Versão e evidência |
|---|---|
| Última versão reportada em uso no posto | `638819e5289224142eb38a4398d16fc4611a4425`, entregue como AMES e referida como “AMES (8)” pelo operador. Em Hoje e no último dia produtivo, a Linha 2 ainda falhou. A identidade do ZIP foi conferida. O relato de uso e as telas são a evidência física disponível, sem leitura nova da identidade do processo ativo. [Código](https://github.com/pedrokam700/Central-de-Controle-/commit/638819e5289224142eb38a4398d16fc4611a4425) · [Pacote](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/46031189639/artifacts/15214488399) |
| Última candidata gerada | `fcf7a73f7483ac360923aff5d19d83e755feea0d`, com coleta 3028 integral por linha e período. [Código](https://github.com/pedrokam700/Central-de-Controle-/commit/fcf7a73f7483ac360923aff5d19d83e755feea0d) · [AMES.zip oficial](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/46037093937/artifacts/15219381223) |
| Último SHA qualificado em laboratório | O mesmo `fcf7a73f7483ac360923aff5d19d83e755feea0d`. Cinco workflows SUCCESS nesse SHA, instalação sintética em Windows, nove telas e verificação dos bytes distribuídos. `physical: PENDING`. [Execução de qualificação](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/46037093937) |
| HEAD da transferência | O commit que acrescenta esta seção é exclusivamente documental. Seu pai é o SHA de produto acima. A cópia local de trabalho estava limpa, com HEAD igual ao remoto e sem stash antes do registro. A qualificação e os hashes se referem ao produto; o SHA documental aparece no topo da PR e da Issue. |
| Confirmado no posto | Agente conectado nas sessões relatadas, coleta exposta na Central e salvamento independente das Linhas 1 e 3 quando a 2 falha. Na 638819e, tela terminal de conclusão parcial com 2 de 3 linhas salvas e repetição das pendentes disponível. A repetição manteve a Linha 2 pendente. A exportação pelo histórico de jobs foi usada; acesso direto sem pareamento foi recusado corretamente. |
| Qualificado apenas em laboratório ou sem validação física dirigida | Coleta integral da nova arquitetura, casos de reuso e tabela compacta, reabertura exata e recuperação do job via agente/SQLite protegido, troca integral Windows com dados sintéticos, ambiente offline, reinício, falha de I/O com STOP R2 e preservação de dados novos. Não há execução demonstrada da fcf7a73 no posto. |
| Pendente | Comportamento do **View** nativo da 3028 para a população integral da Linha 2 sem selecionar resumo, recuperação da coleta real com uma revisão local válida, causa do aviso de revisão recente indisponível no posto, validação dirigida da tabela/reuso e da rotina noturna. Login, sessão, rede e troca real continuam sujeitos a evidência operacional. |

## Próxima ação operacional

**Uma conferência na 3028 nativa, com a instalação atual.** Use TAN10102 (Linha 2), data **26/11/2026 nos dois campos**, **Start 11**, **End 12**, horário do posto, e deixe **Prod Model vazio**. Clique em **View** uma vez. Antes de selecionar qualquer linha do resumo, informe apenas o total da grade inferior: **15**, **outro total** ou **vazia**. O último print manual inverteu as horas (**Start 12, End 11**) no mesmo dia. O resultado vazio desse print deixa a conferência pendente. A consulta pode ser feita com o monitor pausado e o job anterior encerrado para evitar interferência da mesma sessão.

- Se a grade inferior já vier com 15, a consulta sem seleção tem uma confirmação física para esse escopo. Isso orienta a próxima homologação supervisionada da 3028 no produto qualificado, sujeita às condições de troca abaixo. Conclusão exige revisão válida do período real, com linhas independentes.
- Se vier outro total ou vazia, registrar o total e o estado do filtro. Investigar diferença entre o botão View e os parâmetros das grades nativas (inclusive paginação, filtros implícitos, eventos e fase da seleção). O replay sintético não resolve essa diferença. Usar evidência mínima e sanitizada. Não presumir que é necessário remapear toda a página. Evitar outra instalação, novo utilitário ou repetição de um dia inteiro para responder à conferência.

## Evidência física e tentativas que não resolveram

- **24–25/11, 07h–07h**, TAN10102. A Central registrou 258 no agrupamento e 260 no detalhe em uma tentativa e posteriormente relatou linha/modelo incompatível. O formulário e os primeiros registros efetivamente mostraram TAN10102 em outro print; ele não cobre as 13 páginas. A lista de dois modelos do resumo, em ordens diferentes, foi comparada erroneamente à string de um único modelo do detalhe. A normalização exata da lista corrigiu a rejeição inicial em laboratório, mas deixou o bloqueio de reconciliação. Outros totais (246, 245 e 260) foram observados em capturas distintas. Não são contagens fixas do MES.
- **Conferir3028.** Dois relatórios de 25/11 terminaram CANCELADO, com zero consultas e zero comparações. A segunda imagem mostra `SS` no prompt que exigia `S`. O relatório de 26/11 07h20 registrou duas leituras integrais com 245 no detalhe e 241 no agrupamento, 130 ocorrências de fatias concordantes e 115 sem cobertura. Faltou leitura de modelos nos trechos 18h–19h e 19h–07h. Variantes da conferência de tela observaram resultados de períodos/capturas diferentes e foram usadas para controlar o replay, não para atestar o coletor distribuído. A hipótese de mudança de identificador e a de mudança de código de falha produziam a mesma recusa no ensaio e não foram atribuídas à fábrica.
- **26–27/11, 07h–07h**, candidata 7ae90c5c. Os cinco jobs de fechamento terminaram `error/partial`, `progress=100`, com MES ocioso, a Linha 2 recusada e Linhas 1 e 3 salvas. Todos localizaram o primeiro bloqueio em 26/11, **11h–12h, detalhe 15 / agrupamento 11**. O extrato não traz as ocorrências recusadas, os modelos da fatia ou a causa específica da divergência no servidor. Linha 3 teve cinco ocorrências e resumo indisponível nos recibos finais; FPY e quantidade permaneceram nulos. A exibição de 99% era progresso visual, sem significar atividade ou cobertura pendente no job encerrado. A falta de autorização no endpoint de job por URL direta foi comportamento esperado.
- **638819e usada no posto.** O segundo cenário, 27/11 **13h–14h, detalhe 11 / agrupamento 9**, também falhou. A mensagem na rota de fatias citava seleção nativa sem confirmação e falta de uma linha de resumo única selecionável ou grades sem completude. Repetir a pendente recapturou o mesmo problema. O resumo de uma fatia não provava a população do detalhe. O operador relatou falha também em outro computador e associação com dias de múltiplos modelos. Não há causalidade confirmada por posto ou mudança de página. Avisos do DevTools, `unload` e timeout de telemetria não explicaram a recusa 3028.
- **Contraprova em bytes originais da 638819e.** O ensaio independente recebido (`REPRO_3028_AMES8.py`) executou o coletor original na combinação 15/11 com grades estáveis e sem resumo selecionável e reproduziu a recusa. O replay anterior havia criado uma linha selecionável artificialmente. A contraprova Chromium posterior usou ausência de linha e também recusou antes da escrita. Em 79de999a e nos passos por fatia, o recurso a seleção por produto podia verificar casos concordantes, mas não cobria este caso. Esse é o defeito de validação provado no código. A origem da diferença de contagens no MES continua em aberto.
- **Histórico.** Snapshot compartilhado 32 da Linha 2 cobria 26/11, 07h–11h02, e aparecia sob a seleção do último dia produtivo. A janela original foi identificada no cartão. É fallback de outra origem com cobertura menor que 07h–07h. Linhas 1 e 3 tiveram aviso de revisão mais recente indisponível apesar de recibos locais salvos. Houve reprodução em laboratório de ordenação lexical incorreta de IDs numéricos no mesmo horário, sem prova de que isso explica o aviso físico inteiro.
- **Rastreabilidade noturna.** 3074 concluiu no episódio reportado. 2114, 3022 e 3012 ficaram parciais, com login requerido, timeout CDP e rejeição da superfície OPC na rota que exigia Home. O Chrome acumulou abas `about:blank`. A 2114 podia abrir antes de validar a URL/sessão e deixar abas próprias ao falhar; reconsulta 3012 em blocos agravava certos erros fatais de sessão/navegação. 314 tentativas sintéticas de 2114 com sessão indisponível não acumularam abas após a correção. A confirmação noturna no posto continua pendente. [Alteração e pinagem dos gates](https://github.com/pedrokam700/Central-de-Controle-/commit/b5fd082ac47b80fed17fefb99e72797a9152ae20)
- **Reuso.** A tela do posto mostrava linhas redundantes de fontes técnicas para a mesma investigação, inclusive A6900/Export Repair e H01. O código anterior misturava recorrência entre PCBAs antigas com comparação à ocorrência atual. O caso Fingerprint/Fingerprint e falha atual Câmera deve ficar fora do indicador de mesma falha atual. Tela compacta e classificação corrigidas em laboratório, sem afirmação de homologação física completa.

Só os fatos minimizados e os ensaios sintéticos foram incorporados. O extrato privado dos cinco jobs, JSON bruto maior, prints, números de série, nomes, comentários reais, tokens, cookies, HAR, banco, URLs internas e estado do posto não integram o GitHub. O handoff nominal de 01/12 referido na solicitação não estava disponível no recebimento deste checkpoint. As fontes confrontadas foram a retomada anterior de 27/11, os anexos 3028 disponíveis, os relatos do posto, o Git, os cinco runs e os recibos extraídos do ZIP oficial.

## Implementação preservada e pontos de entrada

| Área | Arquivos, funções e decisão |
|---|---|
| Leitura 3028 ativa | [`ames/agent/comment_provenance_3028.py`](../../../ames/agent/comment_provenance_3028.py), `collect_3028_period`, `_work_page`, `_READY`, `_CURRENT_LINE`, `QUERY_LINE_JS`, `_checked_capture`, `_verified_grid`, `_row_multiset`, `_grouped_codes`. Reutiliza uma aba A-MES do posto, com navegação limitada à 3028 quando necessária. O adaptador já constava do atualizador; o coletor histórico CLEAN V3 `ames_3028_live.py` está preservado, SHA-256 `b512d42ad39fad326252264ce57f98f3731db5161ab8625cf5b244dffffad0e2`. Dele vêm `MES_LOCK`, `_ames_window` e os conversores nativos. |
| Consulta integral | Stores ExtJS distintos: `grdListByConds` (resumo), `grdListByConds2` (classificação), `grdSum` (agrupamento), `grdListDetail` (ocorrências). Todos usam `lineId/dateFrom/dateTo/startTimeZone/endTimeZone`. Resumo/classificação acrescentam `area=TA, productionType=LC, procstep='1'`; agrupamento/detalhe usam `prodModel='', orderId='', procstep=1, workShift=ALL`. Preserva proxies/paginação nativos e restaura os filtros/páginas anteriores quando possível. Elimina seleções de resumo, consulta por modelo e subperíodos da entrada ativa. |
| Integridade 3028 | Confere escopo, página, quantidade e total de cada resposta. Exige prova na requisição ou na operação e rejeita contradições visíveis; o proxy isolado não comprova a origem da página. Faz uma segunda passagem com ordem de grades e páginas invertida; compara o multiconjunto dos registros brutos por página, inclusive comentários e duplicidade legítima dentro de uma página. Bloqueia página repetida, resposta não estável e detalhe sem linha/PCBA ou com linha conflitante. Os totais de unidades no resumo, ocorrências do detalhe, soma agrupada e PCBAs distintas têm contratos próprios. Diferença fica registrada; detalhe vazio com defeitos positivos em outra grade é recusado. Resumo ausente deixa indicadores indisponíveis. Produto vem do próprio detalhe, sem completar pelo resumo. O replay de período divergente cobre o escopo da resposta/requisição; não atribuir ao coletor verificação física de qualquer parâmetro que o servidor não exponha. |
| Persistência, linhas e jobs | [`ames/agent/agent.py`](../../../ames/agent/agent.py) `ingest_3028_live`, `_persist_3028_live`, `_run_full_pipeline_job`; [`store.py`](../../../ames/agent/store.py) `snapshot_transaction`, `_occurrence_keys`, `_removed_at`, `defect_reconciliation` aditiva. Uma revisão por linha/período, com multiplicidade, revisões anteriores imutáveis e reconciliação sem apagar história. Falha em uma linha preserva outras revisões confirmadas. Retry autenticado no `/api/v1/runs` com preset `retry_pending` lê o job persistido para repetir somente as linhas pendentes no período original. `ames/agent-client.mjs`, `ames/collection-status.mjs`, `ames/console-monitor-runtime.mjs` projetam resultado, causas por linha e encerramento parcial. Preservar scheduler FIFO, sessão/pareamento e 409. |
| Leitura histórica | `ames/reading-period-controller.mjs`, `ames/console-reading-period.mjs`, `ames/console-view.mjs`, `ames/history-source.mjs`, `ames/agent/canonical.py` (`history_index`, `export_revision`), `ames/agent/agent_hardened_entry.py` (`/api/v1/local-history`). Prioriza escopo exato e deixa visíveis origem, revisão e janela original. Fallback antigo, compartilhado ou parcial fica identificado. Hoje, passado e turno são dimensões distintas. O dia produtivo local vai de 07h a 07h (America/Sao_Paulo). A janela MES com horas inteiras usa a convenção existente de arredondamento da hora final parcial. |
| Reuso, tabela e proveniência | `ames/data/reuse-cohorts.mjs` (`finish`, `materialBoundAtFailure`, `boardHistSeqRecurrence`, `buildReuseCohorts`), `ames/data/reuse-analysis.mjs`, `ames/failure-group-evidence.mjs`, `ames/console-failure-evidence.mjs`, `ames/console-reuse-cohorts.mjs`, `ames/console-reuse-history-timeline.mjs` (`renderReuseHistoryTimeline`, `paginateReuseHistory`). Compara a ocorrência investigada por identidade e vínculos elegíveis. HistSeq 2114 futura ou de outra origem fica fora da âncora. Distingue mesma falha, família, outra e indeterminado; recorrência histórica entre placas fica em dimensão própria. Vínculo temporal de material não implica causalidade. Tabela principal mantém falhas reais, papéis, relógios e comentários comprovados. Passagens 3022, H01/3012 e A6900 ficam em evidência acessível, preservando a fonte e sem atribuição por proximidade. Mantém 2º e 3º+ usos comprovados, bem como o desconhecido. |
| Navegação e abas | `ames/factory-engine/ames/navigation.py`, `ames/agent/ames_3012_live.py`, `ames/agent/ames_3012_strategy.py`. Valida a URL antes de abrir, descarta exclusivamente aba temporária da coleta em falha, preserva aba do operador. Recusa fallback de blocos em erro fatal de sessão ou de superfície Home. `ames/factory-engine/tests/test_pr70_2114_tab_recovery.py` cobre abusos de ciclo de tabs em LAB. |
| Windows, estado e rede | `tools/ames-workstation/00_CONFERIR_ATUALIZACAO.bat` e modo `/identificar` via `TROCAR_PARA_PR69_NOVA.ps1` fazem pré-flight de leitura. `01_TROCAR.bat`, `SAFE_STATE_TRANSFER.py`, `START_LOCAL_CANDIDATE.ps1` coordenam troca, geração e rollback. `check_install_path.py` e embalagem curta tratam MAX_PATH/pip/NumPy. Bootstrap local, MIME dos módulos, dependências web offline e wheelhouse foram verificados no Windows. Autostart: `ames/agent/workstation_autostart.py:configure` e guardian do posto. Snapshot consistente por backup SQLite incluindo WAL. Preservar identidade, configuração, credenciais privadas, outbox/ACK, perfil Edge e Chrome dedicado, e rota persistente da WLAN ao MES com Ethernet coexistente. |

A leitura funcional inicial examinada no histórico Git usava os modelos do resumo para preencher o detalhe (`61a3de7`, PR #22). A rota anterior usava a igualdade dos totais como testemunha e a recuperação por fatias como saída. `fcf7a73` consulta integralmente cada grade no próprio escopo. O requisito funcional é uma revisão consolidada para a linha com todos os produtos, cada ocorrência com seu próprio modelo. Uma visão por produto é trabalho posterior.

## Marcos de código, distribuição e decisões abandonadas

| Marco | Estado registrado |
|---|---|
| `3ab8df55` → `ab81dd98` → `976b451` | Referência Windows isolada após PR97. RED: B continuava carregando motor A, retorno automático desatualizado, MIME Windows afetando módulos e assets CDN faltando offline. Correções e contraprovas preservaram C0 e dados novos, validaram transferência completa, nove telas e STOP R2. O identificador PS1 externo foi bloqueado pela política efetiva no posto. A entrada read-only integrada substituiu a sequência de PS1/PID. [Registro do produto de 19/11](https://github.com/pedrokam700/Central-de-Controle-/pull/98#issuecomment-7019843154) |
| `c6ecb54` → `150c32e` | Caminhos de extração curtos, preflight de wheel/venv e teste dos inventários. [Entrega Windows](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/45424564957/artifacts/14935534959) |
| `e6f03f9` → `61ff10f` → `edf136d` | Período longo, tabela de coletas/reuso, preservação de comentários e escopo, reaplicação da consulta em troca de linha. Reconciliar subperíodos por modelos foi uma hipótese de recuperação. [Entrega por período](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/45460880238/artifacts/14953580749) · [Entrega de troca de linha](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/45595973088/artifacts/15014161530) |
| `44abdb5` → `8607e25` | Aliases e colunas nativas por grade, identificação da posição da divergência, reaplicação de filtro e reconhecimento de cada modelo em listas, inclusive ordem invertida e rejeição de código apenas parecido. Passou em Chromium/SQLite. Persistiu a recusa física por confirmação independente das consultas menores. [44abdb5](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/45600829600/artifacts/15015513195) · [8607e25](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/45670108649/artifacts/15049987961) |
| `8be3bd3` → `b5fd082` → `79de999a` | Consulta explícita da cobertura de modelos em fatias sem resumo e contenção das falhas noturnas de abas. 79de999a aceitava divergência mediante validação nativa por seleção. O ramo com ausência de resumo continuava inconclusivo e a seleção podia atender só um produto. [Entrega da noite](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/45801525086/artifacts/15108021787) · [Entrega 79de999a](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/45819846757/artifacts/15117667306) |
| `f8fc44c` → `1b224f6` → `7ae90c5c` | Transação por linha, multiplicidade e reconciliação. Gates detectaram alteração imprópria do coletor selado e divergências com contratos de duplicação. Usar módulo novo deixou de ser viável por inventário do atualizador selado. O adaptador já distribuído passou nos gates, e no posto L1/L3 seguiram salvando. L2 falhou na rota por fatias. [Pacote 7ae90c5c](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/45981193226/artifacts/15189398648) |
| `1ab09e3` → `1f9b32d` → `638819e` | Tentativa de confirmação nativa independente por fatia, observabilidade, retry, leitura de revisão e semântica de reuso. Ajustados gates de evidência visual/estática e âncora temporal 2114. Qualificada em Windows. No posto e na contraprova faltava resumo selecionável, logo a mesma arquitetura de seleção voltou a bloquear. |
| `fcf7a73` | Consulta integral, sem depender de resumo ou de igualdade semântica entre fontes, revalidação integral e qualificação do produto atual. Ausência de seleção exercitada explicitamente. Pendência nativa descrita acima. |

Evitar repetir como solução: correr o mesmo retry em loop, reduzir fatias como correção principal, inventar uma linha de resumo nos testes, aceitar dados só por contagem, inferir cobertura por modelos resumidos, forçar igualdade entre fontes ou gravar por linha sem validar paginação/escopo. Não usar assinatura de campo volátil ou divergência de comentário como licença para soltar verificação. Cortes de tela, igualdade de FPY e release anterior não provam integridade de captura.

## Evidência preservada da qualificação e como reproduzir

| Execução GitHub no SHA fcf7a73 | Resultado observado |
|---|---|
| [46037093937 — Windows e distribuição](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/46037093937) | SUCCESS. 26 verificações no recibo, incluindo um RED esperado para arquivo só de fonte sem wheelhouse. Preparação A/B, GUI nativa, WFP, backup/WAL, troca pela entrada real `01_TROCAR`, guardian/Run, novo motor, reinício, nove telas e STOP R2 por falha de I/O. WFP e os dados são do LAB. O diálogo humano e a rede fabril não foram exercitados. |
| [46037093744 — regressões integradas](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/46037093744) | SUCCESS. Python, Node, Chromium, leitura 3028 e regressões existentes. |
| [46037093748 — P04 Windows](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/46037093748) | SUCCESS. Preflight e contratos Windows. |
| [46037093955 — LAB D01/D02](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/46037093955) | SUCCESS. Isolamento e regressões do atualizador em Windows/Linux. |
| [46037093692 — P08](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/46037093692) | SUCCESS. Gerações de fonte, provas de preservação e leitores nativos. |

- [`scripts/install98/browser-3028-replay.py`](../../../scripts/install98/browser-3028-replay.py): execute com os caminhos `ames-agent` e `frontend/Central-de-Controle-/ames` do ZIP extraído, usando um checkout do SHA de produto para o script. No ZIP exato, **11 casos aceitos e 10 recusados**. Aceitos (detalhe/agrupamento): 15/11 e 11/9 sem resumo ou seleção, 245/241 com modelo ausente do resumo e comparação separada de modelos, 293/275, 294/274, 35/35, 15/0, 48/40 sem paginação do agrupamento, 15/16 e 3.775/3.639 em 60 dias. A consulta integral foi comparada com o multiconjunto de consultas individuais em fixture com o mesmo escopo; o SQLite, a revisão canônica e a interface conservaram identidade/multiplicidade. Recusados: página repetida, página ou grade de página única mutável, página incompleta, outra linha, linha ausente, escopo de período/modelo divergente, detalhe vazio sem sustentação e requisição com página errada.
- [`scripts/install98/period-3028.test.py`](../../../scripts/install98/period-3028.test.py): execute com `python -B` no checkout de produto. Sete testes focados incluem gravação/transação por linha, ocorrências, revisão e recuperação de histórico. Replay HTTP protegido do pacote comprovou conclusão parcial, nova tentativa só da pendente após reinício com SQLite, mesmo período, acesso bloqueado sem pareamento e leituras imutáveis.
- `scripts/agent-canonical.test.py`, `scripts/ames-reading-period.test.mjs`, `scripts/ames-agent.test.mjs`, `scripts/ames-reuse-cohorts.test.mjs`, `scripts/ames-reuse-timeline.browser.mjs` e `scripts/ames-performance-equivalence.test.mjs` são entradas de regressão. Usar fixtures da falha atual, vínculos históricos, futuras/incompatíveis, mesma família, múltiplas ocorrências/PCBA, leiaute PT/EN e claro/escuro, navegação e desempenho. O resultado de visual/reuso veio do pacote 638819e; o frontend está preservado na candidata posterior, à exceção da identidade de build/cache.
- `scripts/install98/source-contract.test.py`, `prepare.py`, `full-switch.py`, `nine-screen-probe.py`, `complete-archive.py` e `delivery-gate.py` descrevem a prova Windows e o empacotamento. `scripts/verify-complete-candidate.py` recebe o ZIP interno, `--sha` do produto e o recibo de dependências do transporte, além de destino de extração e recibo. Usar `QUALIFICACAO_LAB.json` para qualificação e `complete-archive-receipt.json` para completude de arquivo. O segundo registra uma fase anterior à instalação qualificada. `progress.json`, `independent-archive-receipt.json`, `dependency-receipt.json`, `nine-screen-receipt.json` e `SHA256SUMS.txt` acompanham o transporte. IDs acessórios do run Windows: `15217982707` (evidência Windows) e `15217772880` (qualificação interna). A qualificação exige o artefato da execução real com SHA e identidade verificados.

### Integridade dos pacotes

| Produto | AMES.zip SHA-256 | Central.zip SHA-256 |
|---|---|---|
| [fcf7a73 · 15219381223](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/46037093937/artifacts/15219381223) | `dc224832d99351d468fa1f3cf5b2ec8208ff9a9776ebd869e5e4a8a46985e52c` | `2a1a3f720935dda76c39de231152029b0ddbe5e6846f34a2ec0353caf26eec29` |
| [638819e · 15214488399](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/46031189639/artifacts/15214488399) | `849c2c90755eb8f3d060858b9c084f8d1351968903c0f29ee0cd9dfd267d6426` | `d7be0c62f70573c884755e119782a4f8b7ea79af8a694303e1c412ace5e77195` |
| [7ae90c5c · 15189398648](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/45981193226/artifacts/15189398648) | `05068a254de3ba1bf8b2e96559f7e4178076d70d8ab7bc85c54af66a94bcf8cc` | `c2010638524729074ea360d2d24b137b7f44916bb48ef15c376dd41c13a46849` |
| [79de999a · 15117667306](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/45819846757/artifacts/15117667306) | `3e3e8f8fff7502298cc8c0d75243b9d3413b1a9b449445ee4e5dcab43de23500` | `b7edea23b141246bf5203aedb0ee3b06e9fba9fa334e814fd2f1976f5eb5e972` |
| [b5fd082a · 15108021787](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/45801525086/artifacts/15108021787) | `2a92f8a00502b256a927696148f72db82614c089384511a41ea12ced9d508bb6` | `2bb74553cddea9675be5929f5804d63bd927f944e25f07fb8c4fb60d5d53990a` |
| [8607e256 · 15049987961](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/45670108649/artifacts/15049987961) | `825c413d30a8b0b797830fa3afb12f47ad9ffc76e55fa65596d8ee3d0f5f85b3` | `0224056a78deed0441b031b4eaff4460045e388a2a9d5b4e6466435438b5d573` |
| [44abdb50 · 15015513195](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/45600829600/artifacts/15015513195) | `219f73760f0c50888cd80f5d2213173390070d812de8c9a96e8193de840cd921` | `112f15a663199ea2a5aef29668fe220358bf8d0a4a6a3d2b36d2913e7a559ada` |
| [edf136da · 15014161530](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/45595973088/artifacts/15014161530) | `db2c90b462ed7767f3d5d78a2c41ccee9527e7f0a1fe0d15d3d2fb2c5d41e4ba` | `b1ff5f8324051109146719bb3740cf872027a67393482d40e494f1acbaded1fd` |
| [61ff10f1 · 14953580749](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/45460880238/artifacts/14953580749) | `2694851bdc95beb172cb3ff98904deb6e5ddc4de0163f4ee33fbd9c657c13744` | `1657d153d0e5280ca7f4de532c7ce5466ea13d8e200fcc63d13a63ea499145d0` |

Na fcf7a73, transporte de 69.681.854 bytes, ZIP interno de 69.582.872 bytes, 395 entradas (394 verificadas no manifesto mais o próprio manifesto), 21 wheels offline, CRC PASS nos dois níveis, extração passiva comparada às fontes e ensaios com os arquivos distribuídos. Em relação à 638819e, 378 membros iguais, 17 alterados, nenhum incluído ou removido. Entre os alterados estão adaptador 3028, identidade/cache, instruções e recibos, script de troca com novo SHA e seis wheels reempacotadas. Banco/Store, BATs e coletor histórico mantêm os bytes. O transporte oficial está retido até **27/12/2026 às 13h58 (America/Sao_Paulo)** segundo a API do GitHub. Os resultados, hashes e insumos de reprodução acima continuam no Git após a expiração, que pode retirar o download e os logs. O pacote exato pode ser guardado pelo operador como cópia privada, preservando os hashes. Nenhum pacote novo integra este fechamento.

## Critérios para prosseguir e aceitar uma entrega

1. **3028 no posto.** Comprovar o comportamento nativo na conferência única e, em piloto autorizado, a coleta em Hoje e no último dia produtivo (incluindo o intervalo com dois produtos). Obter revisão local nova e consultável para a Linha 2, com linha e janela corretas, ocorrência/modelo/multiplicidade preservados, indicadores do resumo e agrupamento nativo independentes. Comparar identidades e multiplicidades dentro do mesmo escopo. Escopo inválido, dados mutáveis, páginas ausentes/repetidas, subconjunto e detalhe vazio incompatível continuam motivos de recusa. Garantir que Linhas 1 e 3 possam salvar independentemente.
2. **Histórico e interface.** Validar reabertura da revisão local, mudança de linha, reinício e fallback rotulado sem substituir dados atuais. Confirmar semântica de reuso por ocorrência vigente, visibilidade dos vínculos/horários/nomes comprovados e tabela operacional compacta com detalhes técnicos acessíveis. Nenhum estado desconhecido vira zero ou “primeiro uso”. Manter cobertura e progresso separados.
3. **Superfícies e dados.** A matriz canônica de 30 requisitos continua aplicável a 3028/3074/2114/3022/3012, FPY/Check FPY/Top3, Consulta SN, rastreabilidade, AT offline, CORA, nove telas, alertas, desempenho, reuso e horários produtivos 3022 (A6900 não é horário produtivo). Preservar agrupamentos, histórico por passagem, papel e origem. Manter isolamento por posto, linha, período, snapshot e revisão, além de SQLite/WAL e sincronização Firebase sanitizada. [Matriz de continuidade](../audits/PR98_MATRIZ_CONTINUIDADE_INSTALACAO_20261119.md)
4. **Troca física futura quando autorizada.** Identificar A pelo fluxo existente e pela identidade vigente, controlar jobs e filas/ACK. Extrair o transporte e o ZIP interno em pasta curta, nova e vazia. Executar conferência integrada antes do BAT de troca, validar backup C0 privado e restaurável, verificar política, rede persistente e exclusividade do guardian/Run/porta. O posto mostrou Windows PowerShell efetivo `Restricted` com escopos `Undefined`; isso não implica política corporativa. Resolver um bloqueio real com o responsável, sem alteração implícita ou Bypass. O autostart antigo registrado para a raiz PR70 foi desativado com retorno de sucesso; o agente em escuta naquele momento tinha outra raiz. A ativação efetiva da entrada nova precisa da própria conferência. Preservar dados A/C0, WAL, filas/browser e o novo estado de B. Se B pode ter escrito, STOP R2 e nunca reabrir A antiga ou restaurar banco anterior sobre B. [Roteiro supervisionado](../homologation/PR98_ATUALIZACAO_SUPERVISIONADA_OPPO_20261119.md)
5. **Próximo trabalho de código, quando sustentado por evidência.** Manter a PR e o ramo, iniciar de fcf7a73 mais este registro documental, executar regressões focadas e fazer qualificação completa somente para o próximo produto real. Confirmar cinco workflows, Windows, extração/manifesto e bytes do SHA exato. O handoff fica no arquivo documental já previsto pelos gates de preservação do repositório. O novo registro não é uma nova aprovação de produto.

---

**Cronologia original da PR #98.** As orientações abaixo valiam para os checkpoints datados. Para retomar, vale a próxima ação no início deste handoff e o topo da Issue #99.

> **Fechamento LAB confirmado em 19/11/2026:** produto congelado
> `3ab8df55e03fa2b961df100649de6541d2232bd6`, cinco CIs SUCCESS e download final
> conferido no checkpoint 7008796942. Homologação física/operacional PENDENTE.
> As seções antigas abaixo preservam a cronologia RED/GREEN; não são instruções
> para repetir trabalhos já aprovados. Ver o fechamento e a próxima etapa ao final.
> [Roteiro supervisionado OPPO](../homologation/PR98_ATUALIZACAO_SUPERVISIONADA_OPPO_20261119.md).
> [Matriz de continuidade — 30 requisitos](../audits/PR98_MATRIZ_CONTINUIDADE_INSTALACAO_20261119.md).

# Instalação Windows — continuidade após PR97, 18/11/2026

Base exclusiva 52efc38182401e708dd9f80c6c57a27e7b8726ab. Checkpoint obrigatório
https://github.com/pedrokam700/Central-de-Controle-/pull/97#issuecomment-6988262193
lido integralmente. Usuário autoriza execução REAL de instalação/atualização
somente em Windows descartável, isolado e sintético. Não autoriza fábrica.

Esta missão não confunde download/CRC/AST com funcionamento. Primeiro ensaio:
24 inputs oficiais com URLs/SHA256 fixos, 13 wheels P04 e seis fontes GUI reais,
PyMsgBox/Pillow e ferramentas de build. Depois de download verificado, exigir
Windows Firewall + prova WFP de bloqueio de conexão por PID, com loopback positivo.
Sem essa prova, não executar fonte GUI, builder ou agente. Não desativar checks
para fazer o runner passar. Não usar módulos falsos.

Após contenção, construir as seis wheels genuínas offline, preparar instalações
A (fontes EEDACC65) e B (candidata desta branch), executar 01_INSTALAR /prepare,
importar backend GUI real/screenshot, iniciar START_AGENT_CANONICAL de A,
parar processo próprio, produzir WAL sintético confirmado, preservar C0, executar
SAFE_STATE_TRANSFER real, iniciar B e conferir SQLite/identidade/históricos,
reiniciar B depois de nova evidência. Provas parciais não qualificam 01_TROCAR
inteiro nem nove telas renderizadas: essas etapas ficam explicitamente pendentes.

RED independente já reproduzido antes de correção: config.engine_dir absoluto
de A é copiado sem atualização para B; nova versão continua carregando motor A.
Seis testes/um FAIL, preservação/backup anteriores PASS. Também foi identificado
no código retorno automático A depois de tentativa de iniciar B; ainda requer
contraprova e correção antes de qualificar rollback com dados novos.

Fonte da fixture EEDACC65 é Git, não bytes do ZIP antigo ausente. Banco e todos
os dados/identidades usados são sintéticos. Nenhum SQLite/MES/PC/credencial real.
Isolamento por programa cobre processos auditados; não é promessa de sandbox
universal contra código hostil. Runner sem prova WFP = STOP, não GREEN.

Próxima ação exata: conferir CI da branch work/ames-windows-installation-20261118,
provas GUI/contenção/instalador e primeiro boot; corrigir somente causas
demonstradas, sem perder dados novos e sem retirar barreiras produtivas. Exigir
regressões anteriores no SHA final antes de qualquer declaração de candidata.
G0–G7/homologação física e uso no computador da fábrica PENDENTES.

## Checkpoint: motor e contenção

RED publicado 64e19f77b6b87e0a42a1c66930792034a6c38cb7, CI
https://github.com/pedrokam700/Central-de-Controle-/actions/runs/44376199516
(uma falha real em seis contratos). Correção mínima do helper: reconhecer apenas
engine_dir absoluto dentro da geração A e planejar B/factory-engine; recusar
override externo/relativo e candidato incompleto antes de gravar. Configuração
original e backup privado continuam fiéis; os demais campos e SQLite/token não
mudam. 13 contratos sintéticos de transferência e quatro anteriores passam
localmente; isso ainda não é GREEN Windows nem qualificação do pacote final.

O primeiro runner recusou prefixos de firewall e o segundo não encontrou o log
imediatamente; ambos pararam ANTES de GUI/agente. Contraprova com espera limitada
do audit log nativo passou em c6847c72c07e1297bf46030a3f828b990b0dd089,
https://github.com/pedrokam700/Central-de-Controle-/actions/runs/44377550040:
loopback positivo e evento WFP de bloqueio vinculado ao PID. Build GUI real
prosseguiu; seus resultados e boot ainda devem ser conferidos integralmente.

## Ensaio real: dependências e recusa do primeiro boot

Em 81cec4f51e79fa00c04616dbaeec1914aea6aaea, run
https://github.com/pedrokam700/Central-de-Controle-/actions/runs/44379328512,
ambos os instaladores /prepare, GUI nativa e screenshot 1024x768 passaram.
Pillow 11.3.0 é provisionado apenas para a captura adicional do TESTE; não é
importado pelo runtime da Central nem justificativa para mudar requirements.
O primeiro boot real de A foi recusado: `Processo criado nao confirmou a
identidade do entrypoint atual`; a tentativa de cleanup recusou UNKNOWN_OWNER,
corretamente sem matar PID não comprovado. Assim, inicialização NÃO passou.

A captura inicial por pipes ficava aguardando descendente; saídas em arquivos
permitiram obter recusa em ~6 segundos. Runs antigos 44378093893, 44378330966,
44378718476 foram cancelados para diagnóstico e NÃO contam como PASS. Recibos
parciais preservados em Actions; novo harness conserva estado/eventos de startup
e observa CIM independentemente. Canonical launcher de EEDACC65 e PR97 tem o
mesmo blob `eeb97b51796056ef4e56924d2327ed902546d8c4`: investigar a causa nativa,
não liberar PID desconhecido nem alterar agente para fazer o teste passar.

No SHA 3ea8012160474fdf0cda61a760a0ecef3d0f4c6a passaram regressões integradas
44378718606 (Node/Python/nove telas), P04 44378718651 e P08 44378718428.
Esses resultados não substituem a exigência de SHA final e instalação inteira.
Transfer helper continua único arquivo funcional alterado até este checkpoint;
agente, motor, UI, requisitos e entry LAB preservados integralmente.

## Causa imediata da recusa nativa (sem relaxar o launcher)

Contraprova 482e0cc1ab478ca3cf6add3b1b7b089ec061e12c / run 44380671098:
observação CIM independente confirma PID/birth/entry corretos. A execução dos
helpers reais revelou `Get-FileHash: CommandNotFoundException`. Get-KnownPackage
recusa corretamente quando a prova dos coletores congelados não é executável.
Assim, a hipótese inicial de atraso de PID NÃO está comprovada. Verificar host
Windows PowerShell 5.1 e evitar PSModulePath herdado de pwsh7 no harness antes
de propor alteração produtiva. Nenhuma verificação de hash/PID foi removida.

## Primeiros boots reais e correção da contraprova de rollback

ac432e1b035220a3f5876cccc207d0111154a60d / 44381194443 confirmou em Windows:
Get-FileHash nativo disponível, A e B com /ready + H1 + root correto, WAL
confirmado preservado em backup/C0 e todos os históricos iguais, B usa motor B,
frontend servido e B reinicia preservando evidência nova. Nenhum agente/launcher
precisou ser modificado para obter esses PASS de componentes.

LIMITAÇÃO descoberta: rollback-probe falhou antes de executar seu trecho real
(PSScriptRoot indisponível no scriptblock extraído). O PASS anterior baseado
apenas em ausência de listener era inválido. Corrigir binding do root, exigir
marcador de execução do trecho REAL e retorno esperado; somente aceitar STOP
explícito + ausência de A + B preservado. Nem erro do harness nem ausência de
listener comprovam recuperação segura. O workflow não deve terminar aprovado
com a troca completa PENDENTE. Nove telas da suíte Linux passaram, mas render
sobre agente REAL Windows ainda está pendente. Nada qualifica uso fabril.

## RED comprovado de retorno desatualizado e correções restritas

f71fff9fb57f7fd345163880fbf37fa778c62efc, CI 44381813261, job
135075824620: trecho REAL de rollback executado, A reiniciou com sucesso depois
de B produzir comentário novo. Recibo `old_generation_serving:true` e B inteiro
preservado: RED é a visão antiga apresentada como atual, não perda de B.

Correção do coordenador: qualquer possível execução B bloqueia retorno e
restauração de HKCU Run antigo. Antes de lançar B, journal CreateNew/Flush(true)
e barreira persistente .ames-update em A sob mutex CanonicalBootstrap; exigir
launcher/helper/guardian antigos idênticos aos contratos conhecidos. A fica
retirada; nenhuma remoção automática da barreira. Falha/abrupto exige supervisão.
NÃO é transação atômica de diretórios nem mesclagem de bancos. R0 anterior ao
limite conservador mantém retorno existente; R2 preserva todas as gerações.

RED adicional publicado em 680e27f9049f19736396fffa42c27da75ee10254: entrypoints
não oferecem partida explícita dos históricos locais sem exigir rota fabril,
embora boots reais tenham comprovado que a aplicação local funciona sem MES.
`-LocalOnly` é entrada explícita de troca/partida local e `-NoBrowser` permite
controle supervisionado sem abrir navegador padrão. NÃO são sandbox: agente e
suas regras permanecem iguais, e isolamento no ensaio é provado pelo firewall.
Fluxo normal conserva a validação de rede e Chrome/CDP; partida local exige
configuração já existente/verificada e não abre Chrome MES automaticamente.
Boot/rota/MES da fábrica continuam PENDENTES.

## Retomada 19/11 — execução integrada da entrada real

Checkpoint independente 6990006741 lido integralmente. Worktree local estava em
01537b0 com nove arquivos modificados; os nove eram idênticos ao remoto cdb0b34.
Cópia privada de recuperação foi preservada antes de sincronizar o HEAD.
No SHA cdb0b34, R2 realmente executou e confirmou STOP_NEW_OR_UNKNOWN_EVIDENCE,
A ausente e B novo preservado; não reimplementar nem enfraquecer essa correção.
As quatro matrizes anteriores desse SHA passaram; qualificação completa segue
pendente somente enquanto entrada completa e nove telas reais não passarem.

RED novo d9131a059d9fae8e4d22fdd9ea70303a1a66c47c: alias descartava argumentos;
wrapper não oferecia escopo LAB verificável nem propagava comprovadamente RC.
Correção proposta/executada somente em runners descartáveis: 01_TROCAR /lab
encaminha -Laboratory -LocalOnly -NoBrowser ao coordenador REAL. Exigir GHA
Windows, raiz RUNNER_TEMP/LAB exata, marcador sintético explícito, evento WFP
nativo por RecordID/PID/destino, regras ativas por executável e configuração
sintética loopback. Não executar preparador de rede fabril. A autorização LAB
é separada de consentimento operacional: OPERATOR_DIALOG=NOT_EXERCISED, sem
clique automático nem aprovação visual simulada. Fora do LAB, recusar /lab.
O fluxo normal conserva o diálogo e a validação de rede anteriores.

A próxima CI executa a cadeia BAT inteira contra instalação sintética A ativa,
guardian e HKCU Run reais do runner. Contraprovas de escopo, WFP e manifesto
precisam preservar A/PID/dados/Run. O caso positivo precisa provar stage,
backup, journal, retirada de A, START_LOCAL real, guardian/Run da candidata,
reinício após registro adicional e recusa do launcher original de A retirado.

Nove telas: abrir o HTML original entregue, sobre agente REAL Windows, perfil
Chrome novo e Playwright genuíno; nenhuma injeção de Auth ou datasets, nenhuma
substituição de app.js/offline-bootstrap. Requests externos são ABORTADOS como
contenção, nunca respondidos com bibliotecas/dados falsos. Registrar screenshots
reais e recibo de cada view. Auth/SDK offline, se bloquear, deve manter a
qualificação FAILURE/PENDING com causa e artefato; não confundir HTML 200 com UI.
Não gerar nova candidata distribuível até concluir os gates exigidos.

## Troca inteira PASS; MIME Windows comprovado RED

SHA 61a4d515 / CI 44506159525: cadeia BAT/PS inteira PASS, RC0, com stage,
backup/journal, guardian/HKCU Run de S, A retirado e launcher original de A
bloqueado. R0 por manifesto corrompido preserva PID/dados/Run. Escopo não-CI e
prova WFP adulterada recusados. Reinício local S mantém linha nova sem apagar
as anteriores. São provas reais do procedimento local, não homologação fabril.

UI continua PENDING. Em e7d8ceafa88a9af98dac25dfec5ae233ff66ecd2,
CI 44507278840 / artifact 14520521641 (SHA256 externo
c54dfa96d222dae5b1bd3287d61145fdcdcfa98c29075be4fa193c533598a136),
HTTP real de offline-bootstrap.mjs é text/plain; Chromium recusa estritamente
módulos antes de Auth carregar. app.js=application/javascript e CSS=text/css.
Não diagnosticar senha/Auth para essa recusa. SheetJS externo também bloqueado.

RED 54447956147f5d0d4b997b333e2adc1c272f56e3 usa a função _send_static REAL,
extraída por AST sem importar agente, em HTTP localhost temporário; associação
text/plain do SO quebra tanto .mjs quanto .js. Correção única na atribuição MIME:
JavaScript recebe application/javascript independentemente do Registro Windows.
Nenhuma outra linha de agent.py muda (contraprova literal da fonte #97 + hashes
fixos nos gates anteriores). MIME dos downloads e demais arquivos permanece
herdado. Sem tocar coletor/SQLite/normalização/auth/rede/guardian. Revalidar UI
real para revelar os próximos bloqueios; não considerar essa correção GREEN
completo nem substituir a Central integrada por mini-app.

## Fechamento das dependências web e fixture genuína de sessão anterior

43f17caf98c9febdcbc9e4969286058fedfc0ecb / Windows 44508716726 confirmou
bootstrap.mjs application/javascript e revelou as dependências CDN Firebase e
SheetJS bloqueadas. RED bdfd3a13 exige a presença delas no resultado real.
3b663353 inclui EXATAMENTE Firebase 10.8.0 e SheetJS 0.20.3, fontes oficiais,
SHA256/tamanho fixos e licenças completas. Build estático confere os inputs e
muda somente locais de importação para mesma origem. Worker conserva revisão
por SHA, inventário de clientes e cache imutável; SDKs usam href absoluto da
origem local e SheetJS entra no precache. app.js/offline-bootstrap/sw originais
não são reescritos no repositório; nenhum projeto/Auth/perfil é trocado.

O guard genérico recusou corretamente um novo teste que tentava emitir estáticos
na suíte protegida. O guard NÃO foi afrouxado: input/hash é verificado sem
builder na suíte; o teste do OUTPUT real é obrigatório no Windows autorizado,
após extrair/verificar B.zip. Um erro de sintaxe do diagnóstico foi corrigido
em 4065b85b; d59cd62d não é validação aceita.

Próxima prova: perfil anterior inteiramente sintético preparado por SDK oficial,
Auth/Firestore emuladores oficiais fixos (CLI 15.37.0 e JAR 1.22.0; Java 21 só
no runner). Binários precisam de hash e bloqueio por executável antes de rodar.
Nunca login/deploy/projeto/conta Firebase REAL. Config/cache em LAB; metadados ADC
desativados e host de fallback loopback. As regras originais são lidas pelo
emulador sem alterá-las. Criar usuário por createUserWithEmailAndPassword e
perfil por setDoc, exigir ACK/cache e rejeição real da elevação user→admin.
Nenhum usuário/JWT é injetado em armazenamento ou no código da candidata.

Backend e servidor de preparação devem ENCERRAR antes de A→S; manter C0 privado
do perfil fechado. A candidata original só restaura a sessão/cache pelo SDK
normal, com Cloud inacessível. Testar também perfil vazio: deve carregar login
legítimo, nunca abrir Console anônimo. No perfil preparado, exigir UID hash
preservado, ausência de conexão a emulador na candidata, nove telas reais,
origem/revisão/dados SQLite via controles históricos genuínos e Excel genuíno.
Sem esse conjunto, manter FAILURE e preservar screenshots/recibos. Sessão de
emulador não é prova de credenciais/permissões Cloud nem do PC operacional.


## Nove telas reais renderizadas; leitura histórica ainda RED

f757462a0b62817e14e95098b4438db0a4d73f54 / Windows 44515615555:
9/9 views renderizadas no HTML original, UID preservado, Auth da candidata sem
emulador, login habilitado e Console fechado no perfil vazio; zero pageerrors e
diálogos. Regras originais recusaram elevação user→admin no backend sintético.
Artefato 14525637556 / SHA256 externo
2bf634f87b8f92c6765766769442f219006171cb172c75ec3cd6d49fd92c0ccc.
Qualificação integral FAILURE: snapshot não selecionado, não mascarado por 9/9.

Causa comprovada da fixture: snapshots P02 têm window_id NULL e summary.period
vazio, intencionalmente; o índice histórico JOIN analysis_windows os exclui
corretamente. O ensaio de INSTALAÇÃO define períodos sintéticos explicitamente
ANTES de C0/A, por Store.ensure_window, sem apagar dados/revisões ou modificar a
fixture P02 compartilhada. Incrementa epoch da fonte sintética quando acrescenta
o vínculo de janela; a projeção nativa reconstrói uma revisão nova normalmente.
Não atribuir isso a perda de dados produtiva nem inventar períodos em leitores.

HTTP 500 /network/status: a proteção herdada network_watch.route_state recusa
host diferente de 172.29.185.215. LAB usa 127.0.0.1; NÃO mudar guardian, alvo ou
rota para contornar a recusa. Capturar mensagem exata do endpoint e classificá-la
como restrição sintética esperada. Qualquer outro HTTP error continua pendência;
rede fabril não exercitada. Cloud externo bloqueado é esperado, nunca sucesso
simulado. Próxima CI exige dados reais do SQLite sintético por controles da UI.


## Consolidação para entrega Windows — 19/11/2026

### Última validação integral antes do ZIP fechado

SHA 782ec43abd10b293a444c629d82528ff6513c510:
Windows 44516837193, integração 44516837428, LAB 44516837424,
P04 44516837156, P08 44516838060: todas SUCCESS.
Artefato fino Windows 14526496426, SHA256 externo
b9f27b0c22b4cf203c68849bfdba5d5c32868e5704b7ee45cc70e004fe8b7beb.
Checkpoint público https://github.com/pedrokam700/Central-de-Controle-/pull/98#issuecomment-7008198363.
A confirmação de 9/9 inclui identidade restaurada, agente conectado, leitura do
SQLite sintético pelo período original e ausência de erro JS/diálogo; não apenas
HTML servido. O perfil vazio conserva login habilitado e Console fechado.

### ZIP fechado e gate de publicação

b7e502d8 acrescenta o fechamento do arquivo instalado com 21 wheels genuínos,
proveniência das fontes oficiais e hashes dos seis resultados construídos sob
WFP. A montagem do arquivo recusa inventário incompleto, hash/corpo/metadados
alterados, versão/arquitetura/origem inesperada e links. Dez contraprovas de
inventário sintético; nenhum desses wheels de teste é instalado.

RED medido na base do builder: zero wheels e ausência do manifesto runtime.
O arquivo fechado inclui todos os wheels dentro dos manifestos principal/local;
B e S NÃO recebem wheels por cópia auxiliar. A é reconstrução sintética da fonte
EEDACC65, cujo ZIP original segue indisponível. Não inventar equivalência binária.
Python 3.12 x64 e Chrome x64 genuínos são pré-requisitos externos explícitos.
Nenhum instalador de sistema ou emulador é colocado na candidata.

O verificador passivo independente compara fontes Git, transformações exatas,
SDKs/licenças/hashes, worker/release/troca/componentes no mesmo SHA, wheel metadata,
recibo externo da construção genuína e inventário/CRC/hash do ZIP real. Exige
extração nova; os 13 testes adversariais originais de arquivo continuam exigidos.
A prova da UI compara também content_hash, revisão, período e contagem de TODOS
os datasets com a API da revisão exata lida do SQLite.

Em b7e502d8, Windows 44517540008 recusou a tag legítima oficial do Playwright
py3-none-win_amd64; a origem e os bytes já estavam fixos no lock. Integração
44517540547 recusou a retirada de frases de segurança do manual. Corrigidos em
61be1f7e sem alterar testes anteriores ou aceitar wheel fora do inventário/hash.
Essas recusas não foram atribuídas a ambiente nem ocultadas.

A publicação é um artefato de candidata, não release/deploy. Só ocorre após
instalar OS MESMOS bytes no Windows, qualificar troca/nove telas/reinício/falhas
e passar as quatro matrizes protegidas no SHA exato. Recebidos publicamente:
ZIP completo, SHA256SUMS, inventário/verificador independente, recibos de
instalação/9 telas/regressões e procedimento. Artefatos intermediários não são
atestado de prontidão; perfis, tokens, SQLite, configurações e emuladores da
fixture ficam privados no runner descartável e não são entregues.

### Falha I/O após dados novos — prova adicional obrigatória

0d634373 acrescenta segunda troca completa S→T: um observador externo ocupa
committed.json com criação exclusiva para provocar uma falha I/O real do
coordenador e insere uma nova linha 3012 depois que T realmente inicia.
Exigir BLOCKED + STOP_NEW_OR_UNKNOWN_EVIDENCE, todos os registros S e T presentes,
S retirada, Run antigo não restaurado e starter original S recusado, com T ainda
detendo a API e seus dados novos. Não substituir função, hash ou aprovação.
Isso testa interrupção do retorno antigo; não promete transação atômica ou
recuperação automática de toda situação. O cenário só é PASS depois de executado
na CI final. R0 por manifesto/WFP/escopo e reinício após kill já são exigidos.

### Limitações e próxima ação

A CI gera recibos com o SHA de execução; a discussão da PR registra os links
finais. Se um gate falhar, preservar o commit/evidência e corrigir a causa sem
publicar o arquivo como qualificado. PR continua DRAFT contra #97. Main continua
b283b1764432f5d90486d38a7553b30542a5c118 e #97 continua
52efc38182401e708dd9f80c6c57a27e7b8726ab (conferidos por refs remotas).
Nenhuma alteração no guardian, rota fabril, clique 3022, coletor, regras de
3074/3022, timeline ou armazenamento operacional. Agente só tem a atribuição MIME
revisada: SHA256 531ae0a15150a8fa7e269f09dbd64d64de50092f407a97b907c4889ddbef1d58.

Instalação original/Windows real, sessão e permissões Cloud reais, eventual
mudança de origem HTTPS/localhost, Chrome/MES, rede e dados físicos ainda precisam
de etapa supervisionada autorizada. P02 real, P04 real/completa, P05/P07/P08 real
e G0–G7 físicos PENDENTES. Nunca oferecer banco desidentificado como recuperação,
limpar Auth/cache para contornar proteção ou restaurar SQLite antigo sobre novos
registros. O manual da candidata contém verificações antes/depois e STOP/retorno.


### Prova do ZIP fechado e R2; transição do worker medida

61be1f7ef9d6e5b402d377a6c1a49a0f6754e7b0 / Windows 44517913273:
ZIP fechado/verificador independente/13 contraprovas de arquivo PASS, 21 wheels;
troca completa PASS e falha I/O tardia da segunda troca PASS. T recebeu nova linha,
conservou todos os dados anteriores, S não voltou e o launcher S foi recusado.
As quatro matrizes deste SHA também SUCCESS. Windows integral ainda FAILURE:
9/9 views renderizaram, mas houve 409 de CSS durante ativação do worker.

O harness esperava serviceWorker.ready, que pode resolver com worker ainda
activating; sua navegação seguinte podia entrar no inventário conservador de
clientes antigos. O worker recusou dependências daquele documento corretamente.
NÃO afrouxar guard/client inventory, excluir CSS, limpar cache ou forçar ativação.
A prova passa a aguardar estado real activated + controlador; só depois realiza
nova navegação. Registra 409 completos com fase e mensagem exata, aceita apenas
recusa legítima ANTES da barreira e exige ausência de 409 na nova navegação,
todas as folhas de estilo carregadas/cssRules e cache SHA/inventário persistente
comprovados por leitura. Erros inesperados continuam reprovando. Sem apagar as
reproduções anteriores e sem mudar runtime produtivo para facilitar o ensaio.


## Fechamento definitivo do produto 3ab8df55 e preparação da estação real

Checkpoint independente lido integralmente:
https://github.com/pedrokam700/Central-de-Controle-/pull/98#issuecomment-7008796942.
Na retomada, HEAD era exatamente 3ab8df55 e a worktree estava limpa; registro
privado de continuidade preservado antes de editar. Nada foi descartado.

### Produto aprovado, sem reconstrução

**SHA de código/ZIP: 3ab8df55e03fa2b961df100649de6541d2232bd6.**
Cinco execuções conferidas por consulta de estado, sem repetir testes/builds:

| Gate | Run | Resultado |
|---|---|---|
| Instalação Windows real sintética + entrega | [44519337968](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/44519337968) | SUCCESS |
| Integração Python/876 Node/Chromium | [44519337941](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/44519337941) | SUCCESS |
| LAB/D01/D02 | [44519337962](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/44519337962) | SUCCESS |
| P04 | [44519337991](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/44519337991) | SUCCESS |
| P08 | [44519338069](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/44519338069) | SUCCESS |

[Artefato final 14527418568](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/44519337968/artifacts/14527418568),
retenção informada até 19/12/2026. ZIP interno
CENTRAL_AMES_CANDIDATA_3ab8df55e03fa2b961df100649de6541d2232bd6.zip,
69.551.529 bytes, 393 membros, CRC geral OK, SHA256
`e503a42702a7931994b2a1f11d7ae01b668a8fc8a743d326871fe209c484a5a9`.
Transporte externo: 9 membros/CRC OK, SHA256
`5f59cb38893032bcaf659f80ec788467833de773c2d73ea2f1ec9379dfc90f40`.
A verificação adicional dos bytes recebidos foi feita e registrada no checkpoint
independente; não foi refeita nesta missão. Manter SHA externo/interno distintos.

QUALIFICACAO_LAB.json exige instalação e nove telas PASS, física PENDING e
factory_installation_authorized=false. Inclui o ZIP fechado com 21 wheels,
verificação independente de fontes/manifestos/hashes/CRC, troca real, SQLite/WAL,
identidade, histórias, motor correto, reinício, nova evidência e recusa do retorno
antigo. A segunda troca com I/O falho após nova evidência exige STOP R2.
O teste final do worker exige ativação concluída, nova navegação, estilos reais
carregados, cache SHA e inventário persistente; não removeu a proteção 409.
Não alterar ou gerar nova candidata para atualizar apenas esta documentação.

### Contexto informado pelo usuário e apoio solicitado

Interface atual: Microsoft Edge em
http://127.0.0.1:8765/Central-de-Controle-/.
Windows/build e raiz ativa NÃO IDENTIFICADOS. Não presumir 0.5.39 ou EEDACC65.
A origem local foi informada, mas UID/perfil/outbox e código servido continuam
sem atestado. Não trocar para localhost, Chrome ou HTTPS para contornar isso.
Chrome/CDP de coleta OPPO e sessão da interface Edge são escopos separados.

O usuário pediu identificação preferencialmente automática e somente leitura,
sem escolher pastas. Suplemento novo, FORA do produto congelado:
`scripts/install98/IDENTIFICAR_CENTRAL_8765_READONLY.ps1`.
Parte do PID proprietário de 8765, exige imagem/argv canônicos absolutos, deriva
root, verifica arquivos por metadados e repete identidade do proprietário. Não
faz HTTP, importa agente, abre SQLite/WAL/config/token/perfis, altera processos,
rede, registro, políticas ou arquivos. Versão do manifesto é declaração, não
prova completa. Saída privada IDENTIFIED/STOP nunca concede lease/autorização.
Porta sem listener, donos diferentes, bind não loopback, metadata inacessível,
comando não reconhecido, link/junction/UNC ou mudança de identidade dão STOP.

Apoio tem suíte própria em Windows descartáveis 2022/2025, metadados sintéticos,
estados privados opacos bloqueados contra leitura e recusa de listener real não
agente, sem requisição HTTP. Não inicia a Central nem usa MES. A primeira prova
44548671756 reprovou sintaxe PowerShell; corrigida antes de qualquer uso real.
Não declarar o suplemento validado até a CI específica concluir.

A workflow já existente ganhou dispatch exclusivo desse apoio; jobs de build,
instalação e entrega anteriores só rodam em push e NÃO são executados pelo
novo dispatch. Commits de apoio/documentação usam [skip ci] para respeitar a
instrução de não repetir gates aprovados. As cinco CIs do produto são as de
3ab8df55, não testes do HEAD documental. A CI focada não é homologação física,
revalidação global nem novo pacote. Runtime e arquivo aprovado ficam inalterados.

### Próxima etapa única e bloqueadores concretos

[Roteiro prático completo](../homologation/PR98_ATUALIZACAO_SUPERVISIONADA_OPPO_20261119.md):
identificação por porta; baseline/versão; pendências de jobs/checkpoints/Edge/
outboxes; C0 íntegro e externo; coordenação dos escritores; compatibilidade;
troca normal; aceite local; piloto OPPO; STOP/R0/R1/R2. Contém entrada de leitura,
critérios GO/NO-GO e registro privado. Não é permissão para executá-los.

Faltam observações e autorização específicas da estação: versão/raiz reais,
contratos de retirada/guardian/todas as sessões; pendências e ACK Edge; método
coerente de C0/exclusividade/restauração com estado externo; Python/Windows/
SQLite/JSON1/tzdata/Edge/Chrome; integridade e dados reais antes/depois; rede,
credenciais/permissões e piloto físico OPPO. O coordenador pode preparar rede/
dependências ANTES do popup. Não clicar para “só diagnosticar”. Seu backup não
atesta browser_sync nem lease e não captura sozinho todo o estado externo.

Não parar A e depois tentar usar o coordenador sem raiz ativa identificável;
a captura e eventual reabertura R0 precisam plano, scheduler sob controle e
baseline atualizada antes de B. R2 nunca volta ao A antigo nem restaura C0 sobre
B. Não limpar journals/cache, inventar vínculos/horários ou confirmar popup sem
prova das pendências. P02 real, P04 real e P05/P07/P08/G0–G7 físicos PENDENTES.
Não houve acesso a instalação, SQLite, credencial, rede, Edge/Chrome ou MES reais.
PR permanece DRAFT; nenhuma instalação/deploy/merge ou alteração de main/PRs
anteriores. A entrega do arquivo não encerra a meta de coletar no OPPO: a próxima
ação é o inventário assistido de leitura, seguido dos gates da estação e piloto,
quando autorizados.


### Apoio de identificação aprovado em teste próprio

Suplemento no SHA `2912b3c064cedb516462f5bfb12eac1330b4832f`,
[CI manual 44549705564](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/44549705564):
22/22 contratos em Windows 2022 e 22/22 em Windows 2025, ambos SUCCESS.
Jobs 135649818232/135649818945. Nenhum teste do apoio foi omitido. Os jobs
anteriores de produto/build/entrega ficaram intencionalmente não executados.
O produto continua exclusivamente no SHA/ZIP aprovado 3ab8df55.

Reproduções anteriores preservadas: 44548671756 recusou sintaxe PS; corrigido
operador para -cnotmatch. 44549300794 passou os primeiros 17 contratos, mas a
criação da fixture de junction interpretava colchetes no caminho; corrigida a
fixture, mantendo o teste positivo de raiz com espaços/colchetes e a recusa de
junction. Não alterar produto, repetir seus gates ou mascarar essas falhas.

A observação completa em fixture não concede GO; o teste de PID com criação
alterada exige STOP. O caso positivo de metadados funciona com SQLite/WAL/SHM/
config/token bloqueados contra abertura. Um listener TCP REAL de PowerShell é
recusado sem o cliente estabelecer conexão/HTTP. Arquivos sentinela permanecem
com os mesmos bytes. Essas provas não são boot de agente real, acesso MES,
verificação física do Edge ou identidade da estação do usuário.

Hash do PS1 independente:
`b655315610ac3459f7a3a91e592c6333f00ba75f6b2bd306c2f10217be27eb51`.
O proprietário pode observar a pasta na saída privada; não pedimos que adivinhe
ou selecione uma instalação. Se formato/estado divergir, STOP com código sem
expor dados. Política Windows bloqueada não deve ser contornada com Bypass.
O suplemento fica fora de A/B/backup e não consta dos 393 membros do produto.

Roteiro também exige verificar o navegador padrão antes de Start-Process:
interface informada é Edge, mas isso não identifica o padrão ou perfil aberto
pelo launcher. Nenhuma troca para Chrome/localhost nem migração de Auth será
feita para contornar pendências. A preparação está publicada; a identificação
da estação, o backup completo e a coleta OPPO continuam etapas futuras.


## Diretriz definitiva e auditoria transversal — continuidade sem novo produto

[Auditoria independente obrigatória 7013286618](https://github.com/pedrokam700/Central-de-Controle-/pull/98#issuecomment-7013286618)
lida integralmente e confrontada com metadados GitHub, objetos Git locais,
implementação e testes disponíveis. Retomada em 310cf7e7, worktree limpa;
registro privado de continuidade preservado antes da documentação. Nenhum
runtime, identificador, teste aprovado ou arquivo da candidata foi alterado.

### Fatos confirmados e limites

- Fonte/linhagem: HEADs #69–73, #75–84 e #86–97 são ancestrais de 3ab8df55.
  #85 é Issue. #74 é paralela; não é perda: #76 contém exatamente o mesmo
  local_sn.py e teste agent-local-sn-operator-evidence da #74. Hashes e comandos
  de conferência estão na matriz. O HEAD posterior de apoio #98 é descendente
  do produto, portanto não deve substituir seu SHA nem ter ancestralidade lida
  no sentido inverso. PRs consultadas seguem DRAFT/abertas; nenhum merge.
- Auditoria de bytes posterior passou a dispor dos ZIPs reais: EEDACC65 345
  caminhos, PR98 393; 345 antigos presentes, 48 novos, 47 antigos modificados,
  298 antigos idênticos e nenhum removido. A antiga indisponibilidade descreve
  o ensaio daquela data; não invalida a prova posterior. Nesta sessão só as
  evidências finas estavam no filesystem, por isso os números de bytes são
  atribuídos explicitamente à auditoria independente, sem inventar nova inspeção.
- Sete fontes AT (quatro módulos e três scripts) comparadas diretamente entre
  Git EEDACC65 e 3ab são idênticas; backend continua conectado. Teste AT dedicado
  não foi localizado pelos nomes desses módulos nos arquivos de teste pesquisados;
  isso não demonstra perda de função nem cobertura específica. Preservar perfis/
  contas existentes e verificar uso/provisionamento real quando autorizado.
- Conferidas fontes e contraprovas de 3012, 2114/Hist Seq, nomes, timeline #86,
  3074 #87, horários #88/BRM, SN/rastreabilidade/FPY, recuperação #72–84,
  identidades de escopo, rede persistente, dependências/worker e R0/R1/R2.
  Não foi reproduzido nem demonstrado novo defeito funcional; não criar patches
  para preencher lacunas físicas por suposição. Travamentos reais L1/L3/2114/
  3012 e contadores/horários físicos antigos continuam sem nova comprovação.

[Matriz objetiva de 30 requisitos](../audits/PR98_MATRIZ_CONTINUIDADE_INSTALACAO_20261119.md):
requisito → origem/PR → implementação → teste/CI → prova → lacuna real. Referências
imutáveis aos arquivos existentes e execuções aprovadas; nenhuma suíte/build foi
repetida. Identificador permanece byte a byte no SHA de apoio validado 310cf7e7,
PS1 SHA256 b655315610ac3459f7a3a91e592c6333f00ba75f6b2bd306c2f10217be27eb51,
CI 44550376501 com 22 contratos por Windows 2022/2025. Produto/ZIP permanecem
3ab8df55/5 CIs aprovadas. Esta continuidade só acrescenta documentação e corrige
a cronologia da disponibilidade dos ZIPs; não gera nova versão.

### Ação operacional preparada

O roteiro existente foi mantido e recebeu referência à matriz, evidência nova
sobre ZIPs reais e tabela STOP→motivo→ação segura. Não se exige que o usuário
adivinhe pastas, procure PIDs ou faça dezenas de comandos. Primeiro: obter apenas
observação pelo identificador, fora de A/B, sem HTTP/SQLite/token/stop/rede. Não
usar 01_TROCAR para diagnosticar nem confundir IDENTIFIED com autorização.

Depois: confirmar versão real e todos os escritores/guardian/Run/jobs; preservar
SQLite/WAL/checkpoints/revisões/config/identidade e estado externo Edge/Chrome/AT;
C0 consistente privado e restauração ensaiada; capacidade e compatibilidade real;
rede/rota OPPO persistente autorizada. A abertura Edge local já é conhecida;
Windows, raiz, UID/perfil/pendências e estado do posto ainda não são atestados.

Somente com janela autorizada e gates fechados: pasta B nova + 01_TROCAR normal,
comparação de todos os registros antigos/novos e nove telas, ativação/estilos/SHA,
reinício e piloto de coleta pequeno com prova independente. Validar clocks e
atores por ocorrência e uso físico sem substituir ausência por zero. Só ampliar
após aceite; R2/dado novo ou desconhecido preserva A/B/C0 sem retorno antigo.

P02 real, P04 real, P05/P07/P08 reais e G0–G7 físicos PENDENTES. Main/PRs anteriores,
rede/guardian/SQLite/perfis/credenciais operacionais intocados. Sem nova PR,
instalador, ZIP, merge, deploy ou acesso OPPO. O ponto de continuidade é a
identificação assistida da estação e o plano de troca existente, não outra pesquisa.


## Retomada 19/11/2026 — bloqueio real de identificação / entrada integrada

**Este bloco substitui a recomendação anterior de baixar e executar o PS1
avulso no cenário desta estação.** Checkpoint obrigatório
[7017792994](https://github.com/pedrokam700/Central-de-Controle-/pull/98#issuecomment-7017792994)
lido integralmente. Retomada em `5d20a1b5211d30d6ca92adc2b685df58f3b1132d`,
branch `work/ames-windows-installation-20261118`, worktree limpa. Estado Git
preservado antes de editar. Nenhum reset/limpeza/restauração ou nova PR.

### Causas comprovadas e limites

- PS1 avulso teve hash correto, mas a execução foi negada na estação, segundo
  evidência do usuário. Todos os escopos Undefined não identificam uma política
  efetiva permissiva. GPO/WDAC/AppLocker, assinatura e edição Windows reais ainda
  não foram observados; não inferir qual controle causou a negativa.
- O resultado anterior da porta é `owner_count != 1`, zero OU múltiplos. A URL
  da aba Edge não comprova listener atual, versão ou desaparecimento de dados.
- O identificador avulso exige listener único. O coordenador existente já tinha
  Identify/RootFor/parser/guardian/Run, mas não possuía um ramo terminal de leitura.
  O BAT normal usa Bypass e pode preparar rede/dependências antes do popup;
  não é um diagnóstico permitido nem uma solução para política corporativa.
- Registro válido pode estar obsoleto; guardian sem listener também não atesta
  a origem/frescor do SQLite. Sem prova, a resposta continua STOP, mostrando
  apenas a raiz candidata privada quando derivável. Não relançar A para obter
  listener. C0/outbox/ACK/escritores globais não são certificados nesta leitura.

### Correção estritamente de suporte

`00_CONFERIR_ATUALIZACAO.bat` delega a `01_TROCAR.bat /identificar`. O ramo novo
no BAT consulta só metadados de política; Restricted retorna exit 77 e
STOP_TI_EXECUTION_POLICY sem carregar PS1. Caso permitido, chama `-File` com
IdentifyOnly sem Bypass/alterar política/executar conteúdo inline. Assinatura e
controle de aplicação continuam sendo aplicados; falha exige TI.

O mesmo coordenador recebe IdentifyOnly e usa seus próprios helpers existentes,
acrescentando leitura fail-closed de TCP/CIM/Run, referências coerentes, hashes
públicos das três barreiras, caminhos locais sem reparse e metadados privados.
Zero/múltiplos/desconhecido/conflito/transição/journal/estado ausente resultam em
STOP distinto. Um proprietário reconhecido resulta apenas IDENTIFIED_ACTIVE:
update_authorized, maintenance_lease, browser_sync_attested e
state_originality_proven permanecem false. O ramo termina antes da transação.
A parte mutável aprovada do coordenador é comparada literalmente com 3ab8df55.
Os helpers normais só recebem a proteção extra de caminho quando IdentifyOnly
está ativo; não há mudança no fluxo fabril normal.

FIRST_RUN_FILES passou a exigir a entrada única numa FUTURA geração íntegra;
REQUIRED_FILES e manifesto já derivam desse inventário. Contratos Python/Node
passam a exigir o novo membro sem excluir os antigos. Somente inventário foi
editado: builder não foi executado. O ZIP 3ab8df55 NÃO foi alterado/reconstruído,
nem contém a extensão. Não copiar arquivos novos sobre ele ou repetir downloads
avulsos. Primeiro fechar o método aprovado pela TI; qualificação e distribuição
integrada posterior ainda são gates próprios, não cobertos pela CI histórica.

### RED / GREEN verificáveis

| Etapa | SHA / execução / resultado |
|---|---|
| RED antes de corrigir | `21b75e2f2af4c1b4bce81c49968feefb6bc7c1bb`, [44587248492](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/44587248492), ambos Windows: RED_NO_ASSISTED_READ_BRANCH_IN_EXISTING_COORDINATOR |
| Primeiros 18 contratos | `a6f514dcc7a578ace4e368dfe340f412a45495a1`, [44587659242](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/44587659242), PASS nos dois Windows |
| Falha de preparação da ampliação | `adc22381ae9748366f50f51d5edbcfd4cfc17fec`, [44587966665](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/44587966665), New-Item -Target tratou colchetes como wildcard; corrigida criação da junction sintética com mklink nativo |
| Contraprova de estado ausente | `affbcbbdb921b95b353a11024904309b31af5da3`, [44588154513](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/44588154513), banco sintético removido ainda recebeu IDENTIFIED_ACTIVE; não atribuir ao SQLite ou a dados reais |
| 24 contratos ampliados | `804c751b11a41dabbd714b0cddb199420e06548d`, [44588562412](https://github.com/pedrokam700/Central-de-Controle-/actions/runs/44588562412), PASS nos dois Windows após exigir atributos literais de cada membro |
| Fechamento de inventário | [7018274828](https://github.com/pedrokam700/Central-de-Controle-/pull/98#issuecomment-7018274828), contraprova AST de FIRST_RUN_FILES ausente, sem builder; entrada acrescentada e teste 25 exige presença |
| SHA final e CI vinculantes | [Checkpoint de fechamento 7018296412](https://github.com/pedrokam700/Central-de-Controle-/pull/98#issuecomment-7018296412), atualizado após a execução do HEAD exato; consultar conclusão, não presumir aprovação por etapas parciais |

A matriz final exige 25 contratos por Windows Server 2022/2025, o parser nativo
anterior (seis classificações + mesma raiz de autostart/entrypoint), sete contratos
Node existentes e três Python BAT/LAB. Sem instalação de dependências, builder,
ZIP ou agente. O job novo só é disparado manualmente com assisted_only=true e
identification_only=false; jobs históricos de construção/instalação não executam
neste dispatch. Não se reporta a seleção focada como nova execução das cinco
CIs completas, dos 876 contratos ou das nove telas já aprovados no produto.

As provas novas incluem tabela sintética de zero/múltiplos/desconhecido,
Run/guardian coerentes/conflitantes, agente temporariamente sem listener, origem
não reconhecida, journal, mudança de observação, UNC/junction, metadados ausentes,
hash público alterado, falha de consulta que não vira zero, privados opacos com
FileShare.None e fingerprint sem mutação. Os processos positivos são metadados
sintéticos, não agentes executados. A cadeia BAT completa também é executada
realmente sobre uma estação Windows descartável vazia, com CIM/TCP/Run genuínos,
e retorna NO_LISTENER_NO_PROVEN_ROOT sem criar estado. Restricted é aplicado
apenas ao ambiente dos processos filhos da fixture; a política da máquina/GPO
não é alterada nem flexibilizada. O sentinela prova que o PS1 não executou.

### Próxima ação exata e bloqueadores

[Roteiro supervisionado atualizado](../homologation/PR98_ATUALIZACAO_SUPERVISIONADA_OPPO_20261119.md),
seção 1: **uma solicitação à TI**, pronta para encaminhar, sem mais comandos,
PIDs, seleção de pasta ou script avulso. TI deve comprovar a política efetiva e
um método permitido, revisar a revisão exata e a distribuição íntegra e aprovar
as leituras TCP/CIM/HKCU Run. Assinar um PS1 isoladamente não torna Restricted
permissivo; não prometer que só assinatura resolve. Se não permitido, STOP.

A aprovação desse inventário não aprova a cadeia antiga de atualização/início
com Bypass. Se a TI exigir alteração/assinatura que muda hashes, preparar uma
revisão íntegra qualificada; não editar A, hashes ou manifesto por tentativa.
A entrada integrada ainda precisa ser distribuída com integridade validada;
gerar outro ZIP antes de resolver a política não fecha o impedimento.

Depois da observação permitida, baseline privada da origem real e versão, todos
os escritores/pendências, C0 consistente e restaurável, compatibilidade Windows/
Edge/Chrome/Python, rede OPPO autorizada e comparação histórica são gates para
uma janela de troca separadamente autorizada. Só então nove telas locais,
reinício, preservação de dados novos e piloto pequeno MES com referência
independente antes de ampliar coletas. Não usar /lab na estação e não abrir A
com histórico velho depois de B possivelmente executada: STOP R2 e preservar
A/B/C0. P02/P04/P05/P07/P08 reais e G0–G7 físicos continuam PENDENTES.

Produto/agente/motor/frontend, coleta, clique 3022, regras fabris e três barreiras
públicas permanecem intocados em relação a 3ab8df55. Main e PRs anteriores não
foram alteradas; PR98 segue DRAFT. Nenhum dado, rede, guardian, perfil, banco ou
credencial real foi acessado. Não há homologação física nem autorização de troca.


## Nova entrega integrada autorizada — 19/11/2026, base ab81dd98

O usuário confirmou controle do computador e liberdade para instalar programas.
Isso substitui a suposição anterior de TI obrigatória: NÃO é um bloqueador
presumido. Foram autorizados ZIP completo integrado, instalação/atualização reais
no Windows descartável com fixtures e publicação do artefato para testar. A
mudança de política e a troca sobre dados reais continuam exigindo confirmação.
Nenhuma operação no computador real foi autorizada por este bloco.

Fonte inicial exata ab81dd988ccae4a5ab766450bc9bdb15af7bb354, worktree limpa e
estado preservado antes de editar. Mesma branch/PR98 DRAFT, sem auditoria geral,
nova PR ou alteração no agente/motor/frontend. Produto 3ab8df55 preservado como
referência anterior; esta entrega será um ZIP NOVO, com SHA/manifestos próprios.

A entrada 00_CONFERIR_ATUALIZACAO já integra FIRST_RUN_FILES. O job assistido
passa a executar também no push e vira dependência obrigatória de entrega, junto
com a instalação Windows e as quatro regressões no SHA exato. full-switch.py
executa a entrada EXTRAÍDA DO ZIP contra A/guardian/Run reais da fixture antes
da troca, sem override de política, exigindo IDENTIFIED_ACTIVE e flags de
autorização false, A intacta e B sem estado. O delivery-gate exige esse recibo.
As provas existentes de instalação, WAL, preservação histórica, nove telas,
reinício e falha de I/O/R2 continuam obrigatórias nos mesmos bytes.

Contraprova local de inventário: listas fechadas LAB/P04/P08 recusavam oito
arquivos já publicados de suporte/documentação da continuação, sem falha fabril.
[Registro antes do ajuste](https://github.com/pedrokam700/Central-de-Controle-/pull/98#issuecomment-7019336415).
Foram acrescentados somente esses oito caminhos revisados; comparação de blobs,
hashes de módulos e comandos anteriores permanece exigida. Nenhum teste excluído.

LEIA_PRIMEIRO/INSTRUCOES no próprio ZIP passam a orientar o teste em seis passos:
extrair em pasta nova; abrir só a conferência; informar status/motivo; STOP se
política bloquear (responsável é o usuário, sem TI presumida); preparar backup
privado consistente/restauração/pendências; obter confirmação antes da troca.
A conferência não abre SQLite/token/config nem instala/inicia serviços. O nome
histórico STOP_TI_EXECUTION_POLICY não significa TI obrigatória.

O recibo final, artefato para download, SHA256, contagens/CRC e CIs exatas serão
registrados na discussão da PR98 depois da qualificação. Não considerar a
candidata entregue por este texto ou por artefato intermediário. P02/P04/P05/
P07/P08 reais e G0–G7 físicos permanecem pendentes. Não usar /lab no computador
do usuário nem presumir sua versão EEDACC65/0.5.39. Sem política alterada, dados
reais, MES, merge, deploy ou atualização operacional nesta preparação.


Ajuste de mensagem antes da entrega: o BAT agora orienta falar com o responsável
pelo computador, sem encaminhamento obrigatório à TI. STOP_TI_EXECUTION_POLICY
permanece apenas como código histórico estável; nenhuma política é modificada.
Como isso muda bytes do ZIP, a entrega final exige as cinco CIs no NOVO SHA;
a execução 44595435931 de 5c4c9e90 é preservada como etapa intermediária.

## Continuidade da 3028 em 26/11/2026

A base deste incremento é a candidata 79de999a8a1178366b260e89a3938c307139b40a da própria PR98. O ZIP baixado do GitHub para essa base contém 395 entradas internas. A identidade do software ativo no posto depende da conferência local.

Na base, três observações sintéticas com a mesma placa, código e hora, duas operações e uma repetição legítima produziram apenas uma linha no SQLite. No lote de três linhas, uma divergência da segunda impediu gravar a primeira e consultar a terceira. A candidata passa a atribuir chaves por ocorrência dentro da origem e janela, aproveitar as chaves históricas compatíveis e gravar cada linha em uma transação que inclui dados, índices, evidência e conclusão. Uma linha recusada aparece como pendente. Uma sessão indisponível interrompe as próximas consultas. A leitura das removidas reconstrói a revisão selecionada. Dados que já tenham se perdido em uma coleta antiga só podem ser recuperados de uma fonte que ainda os contenha.

Cada consulta paginada verifica página, escopo, contagem e conteúdo. A confirmação nativa exige seleção identificada no resumo e leituras independentes dos dois conjuntos. Diferenças por código, inclusive quando se compensam no total, passam pelo caminho de conferência. Duas linhas de resumo disjuntas podem fundamentar um único histórico. A ocorrência conserva o modelo individual. Uma consulta sem resumo verifica as grades de ocorrência antes de registrar ausência. Uma retificação posterior produz outra revisão. A representação JSON de Date é a mesma nas duas leituras nativas. Nos quatro testes da ferramenta V3, datas com fuso, espaços e multiplicidades explicam como isolar diferenças na comparação anterior. A origem física das 35 diferenças de chave segue indeterminada.

Para reproduzir no repositório, executar `python -B scripts/install98/period-3028.test.py`. Para o fluxo com Chromium e Playwright instalados, executar `python -B scripts/install98/browser-3028-replay.py`. O segundo ensaio lê grades ExtJS simuladas em Chromium, publica pelo agente em SQLite temporário, reabre a revisão canônica e verifica os indicadores e filtros na interface. Aceita os diretórios de agente e interface extraídos de Central.zip como argumentos. Os cenários de referência incluem 245/241, 293/275, 294/274 e 35/35. Também exercita resumo vazio, seleção de duas linhas de resumo, agrupamento maior, agrupamento vazio, compensação entre códigos, contaminação e alteração durante a paginação. Apenas dados sintéticos participam desses ensaios.

A Issue #99 contém o recibo específico da entrega após a qualificação e a conferência dos bytes baixados. A medição física no A-MES e a execução noturna no posto são etapas em aberto.

Em 27/11, a qualificação de f8fc44c recusou a alteração no coletor selado CLEAN V3 e a expectativa antiga de duas identidades após importar uma ocorrência mais duas iguais de outro modelo. A versão seguinte mantém o arquivo clássico com o SHA-256 histórico. O adaptador existente comment_provenance_3028.py contém os programas de leitura por período. A qualificação intermediária identificou que o atualizador selado não distribui módulos Python extras. Os leitores viajam junto com esse adaptador já inventariado em todas as rotas de atualização. O teste da projeção canônica exige três identidades nessa amostra e verifica que reler o mesmo lote no mesmo snapshot conserva exatamente essas três. O ensaio com 13 cenários em Chromium foi repetido após essa correção.

## Continuidade no posto em 27/11/2026

O operador informou uso da 7ae90c5c. Cinco tentativas do dia produtivo 26–27/11 salvaram as Linhas 1 e 3 e recusaram a Linha 2 no intervalo 11h–12h com 15 ocorrências no detalhe e 11 no agrupamento. O extrato tem os recibos, mas não contém as grades da Linha 2. A causa física da divergência e da falta de confirmação integral continua em aberto.

Reprodução em Chromium na versão anterior e no novo código: quando a seleção integral devolve um comentário divergente, a fatia de 15/11 é recusada na versão antiga. O leitor atualizado confere seleção, filtros e as duas grades no intervalo exato. Só publica a união se todas as fatias forem comprovadas e o multiset de detalhe for reproduzido pela janela integral. Preserva o agrupamento nativo do período e o obtido das fatias em campos distintos. A coleta parcial continua preservando as linhas confirmadas. O operador pode repetir apenas as linhas pendentes de um job autorizado, com os horários do recibo original.

A leitura diária prioriza a cobertura exata, usa ordenação numérica de snapshots e identifica coberturas parciais de outra origem. Foi reproduzida uma ordenação incorreta com IDs 9 e 11 no mesmo segundo. Os avisos físicos de revisão indisponível não traziam a causa da falha de abertura. A revisão antiga continua disponível em modo de leitura, com indicação separada de recuperação e período.

O indicador de reuso compara cada ocorrência atual às suas evidências anteriores elegíveis. Repetições históricas em duas PCBAs permanecem no detalhe histórico. A tabela de falhas preserva os registros 3012 e as passagens 3022 em Evidências técnicas. A ligação de nome, hora e comentário ao resumo exige prova individual. A auditoria continua exibindo o registro original e o papel de cada pessoa.

A Issue #99 e a PR #98 documentam o SHA e os recibos efetivamente verificados. A homologação física requer nova revisão local da Linha 2 para o dia original.

### 3028 após o retorno físico da 638819e

Hoje e o último dia produtivo continuaram recusando a Linha 2. As duas janelas reportadas foram 26/11 11h–12h (15 ocorrências no detalhe e 11 no agrupamento) e 27/11 13h–14h (11 e 9). A 638819e tem uma contraprova no ZIP: as grades sintéticas retornam as mesmas ocorrências em capturas completas, mas a fatia tem resumo vazio e o leitor rejeita por falta de linha selecionável. O replay anterior criava uma linha selecionável e, por isso, não testava a condição do posto. A mesma faixa de 15/11 sem linha selecionável também foi reproduzida em Chromium contra os bytes da 638819e.

A leitura 3028 mais antiga encontrada no Git (61a3de7, anterior à integração da PR22) já obtinha os modelos do resumo e executava as grades de ocorrência para cada modelo. Também rejeitava somas não nulas de agrupamento diferentes do número de ocorrências. A evolução introduziu confirmação por seleção e subperíodos, mantendo essa dependência. A consulta sem produto já existia na recuperação de resumo vazio. O recibo físico anterior da Linha 3 registrou cinco ocorrências nessa rota com resumo vazio. Isso é evidência dessa linha e janela, sem estabelecer o comportamento da consulta sem produto nas janelas da Linha 2.

A implementação ativa agora consulta todos os produtos diretamente pela linha e pelo período, usando `prodModel:''`, `orderId:''`, `procstep:1` e `workShift:'ALL'` nos proxies ExtJS originais de detalhe e agrupamento. Resumo e classificação mantêm seus parâmetros de produção. Cada grade tem duas leituras completas em ordens inversas de página. O leitor compara respostas, totais próprios, páginas e o multiset de cada página, com o escopo da operação quando exposto pelo Ext. Mantém o agrupamento nativo, o modelo individual e todas as ocorrências. A soma do agrupamento e os indicadores do resumo não limitam a quantidade de ocorrências detalhadas. Detalhe vazio com evidência de falhas no mesmo período fica inconclusivo. O caminho ativo independe de seleção de linha no resumo. Também não usa seleção de resumo para reconstruir períodos. As transações SQLite continuam independentes por linha.

O teste `python -B scripts/install98/browser-3028-replay.py` inclui as duas janelas com resumo vazio e sem elemento de seleção, modelos omitidos no resumo, duplicatas legítimas, alteração de comentário, página incompleta/repetida, total divergente da quantidade detalhada, período/modelo conflitantes e 3.775 ocorrências. A união das consultas individuais da fixture é comparada à consulta integral e ao SQLite pelos registros completos e sua multiplicidade, antes da projeção no painel. A única verificação física pedida é a resposta da grade de detalhe ao clicar em View na 3028 com a Linha 2, 26/11 11h–12h e Prod Model em branco, antes de selecionar qualquer resumo. Nenhuma atualização do posto é necessária para essa conferência.

## Campos técnicos da tabela de reuso · 02/12/2026

Base de produto `101dc8ea1b973e3849e6c0951be4171387172df4`. Os prints mostraram análise 2114 e classificação corretas para casos Airtightness, com lacunas de horário, técnico, comentário e reparo. Os prints não atestam o SHA efetivamente servido, os registros SQLite nem a cobertura 3012/3022. [Auditoria independente](https://github.com/pedrokam700/Central-de-Controle-/issues/99#issuecomment-7353347487) · [RED](https://github.com/pedrokam700/Central-de-Controle-/issues/99#issuecomment-7353506803)

- Causa na projeção. O SQLite já tinha Repair User e Repair Comment da 3028 e podia guardar Repair Time e nome explícito no registro bruto. A lista canônica cortava esses fatos. A projeção v15 passa apenas os campos escalares da própria fonte e recupera nome explícito da 3012 e os campos disponíveis da 2114. Revisões exportadas anteriormente continuam imutáveis. Nenhuma migração de tabela, alteração no coletor ou envio de registro bruto.
- Causa na tabela. A tabela compacta introduzida por `1ab09e315262a886e9de1e0b93d41c6a6ab105db` exigia um identificador de reparo comprovado anexado à falha. O exportador marca 3012 como candidato e não fabrica esse identificador. A tabela agora complementa a falha quando o vínculo é explícito ou a identidade PCBA, código e Defect Time com segundos corresponde de forma única e compatível. A coincidência de falha por si só não soma duas intervenções. Dados complementares incompatíveis com um reparo já descrito ou múltiplos atendimentos ganham linhas próprias. Evidências técnicas mantém os registros originais, inclusive os espelhos comprovados e as passagens rotineiras.
- Apresentação. A 3012 sem associação individual fica em linha própria. Na 3022, a passagem AT pertinente tem posto, horário e papel de operador observado em seu próprio registro, sem transformar Tran Time em Defect Time ou Repair Time. O nome pode ser recuperado por identidade de PCBA e ID com fonte compatível, inclusive fora de A6900. Sem nome comprovado, o ID e seu papel continuam visíveis. Os comentários de cada intervenção são exibidos por inteiro. As oito colunas, indicadores, taxonomia, regras de presença e anterioridade permanecem na mesma organização.
- Causa no cache. A tela memorizava a promessa que falhou durante toda a sessão. Ao reabrir o detalhe, tenta novamente só a fonte local que falhou e reutiliza a resposta bem-sucedida da outra. Lê o cache apenas com identidade ativa condizente com a extração. As observações já carregadas continuam visíveis. Conferências não iniciam coleta MES.
- Provas. SQLite descartável com dados originais e revisão imutável. Contraprovas de PCBAs sintéticas, repetição do código em horários distintos, linha/revisão conflitante, candidato sem vínculo, horários distintos, nomes/IDs, análise 2114, estado Y/N, restauração do cache e cópias de uma mesma falha. Chromium mede as células visíveis e as oito colunas antes/depois com o mesmo cenário. Homologação física permanece pendente. Na estação, compare a revisão da imagem com a candidata e verifique os registros 3012/3022 preservados antes de considerar nova coleta.

## Nomes de técnicos e duplicatas no reuso · 02/12/2026

A base foi `c501ea5bed85c11c91e7beb615a307df17195beb`. A resolução por PCBA impedia o reaproveitamento de nomes já registrados na própria fonte. O Dashboard consulta somente os logins que vai exibir e usa a origem SQLite da extração como domínio de identidade. Reutiliza pares explícitos já armazenados em 3012, 3028 e 3022, inclusive de outras PCBAs, linhas e períodos. A leitura também funciona após reabrir o SQLite, sem cadastro paralelo ou consulta ao MES. O campo direto tem prioridade. Um conflito sem nome direto mantém o código de usuário. Consulta por SN conserva a resolução anterior.

No primeiro caso, a 3028 pode trazer nome no campo legado Repair User e a 3012 pode trazer o par nome/ID. A apresentação consolida quando a falha já está identificada e os horários exatos, o comentário e o nome/ID corroboram o atendimento. Se houver outro atendimento efetivo na mesma ocorrência, ele conserva sua linha. No segundo caso, a projeção canônica e o cache podem referir o mesmo evento 3022 por referências de armazenamento diferentes ou relógios equivalentes. A linha operacional é consolidada pelo ID durável com fatos compatíveis ou pela sequência nativa comprovada com operação, posto, relógio, PCBA e operador. Uma passagem de origem conflitante ou sequência diferente continua independente. Os registros de origem permanecem em Evidências técnicas, com o layout, os campos, a paginação, os indicadores e as demais regras preservados.

As contraprovas usaram dados sintéticos no Node, Chromium e SQLite reaberto, incluindo conflitos, papéis separados e eventos distintos. A publicação tem fallback para listar os runs sem o índice secundário de SHA vazio, com revalidação do SHA, branch, evento, workflow e conclusão de todos os gates. Homologação física pendente. [RED](https://github.com/pedrokam700/Central-de-Controle-/issues/99#issuecomment-7355353638)

## Duplicidades de componentes e históricos no Dashboard de reuso · 03/12/2026

Base `a07c5e260655c7c1a5fe070598cfb7d549b798c0`. O campo de tipo literal podia criar dois componentes para o mesmo Material SN. O Dashboard usa as equivalências exatas UBoard/U板/U板UBoard, ABoard/A板/A板ABoard e TopCover/上盖/上盖TopCover antes de formar a população. As três traduções já existem no relatório integrado do motor. O rótulo original de cada evidência fica na auditoria, e os outros consumidores do modelo conservam o comportamento anterior. Os indicadores recebem a população corrigida e continuam usando as mesmas fórmulas de classificação, contagem de usos e recorrência.

A associação comprovada entre 2114 e 3012 segue a identidade individual disponível, com PCBA, escopo compatível e confronto de código e relógios. Sem essa prova, a análise 2114 sem horário ou dados de atendimento fica em Evidências técnicas, com associação indeterminada, quando há candidato 3012 datado da mesma PCBA e código. O Hist Seq permanece como ordem nativa da 2114. A 3012 não fornece a mesma sequência para uma junção. As horas, os nomes e os comentários de intervenções independentes permanecem em suas linhas. Os registros 2114 com evidências próprias diferentes permanecem auditáveis, e os contadores usam os registros de origem.

No Chromium, a fixture reproduziu 8 → 5 componentes e 15 → 12 linhas operacionais para a peça de sexto uso. Permaneceram os seis usos, 16 observações técnicas, oito colunas, recorrência entre placas distintas e os dois atendimentos legítimos do mesmo modo. Os prints do posto comprovam os sintomas na candidata anterior. Homologação física da nova candidata permanece pendente. [Contraprovas RED](https://github.com/pedrokam700/Central-de-Controle-/issues/99#issuecomment-7377227719)

## Uma linha por PCBA e código de falha no Dashboard de reuso · 03/12/2026

A base `da563742f3fcd71a92e1adb27b4de93975c7e853` mantinha linhas extras quando a coincidência entre 2114 e 3012 não permitia junção. A apresentação agora aplica a mesma identidade PCBA e código em todo o Dashboard. Exibe a ocorrência atual da 3028 quando disponível. Para um modo histórico, prefere a ocorrência com mais informações comprovadas, com desempate por análise e data. O preenchimento de uma mesma linha exige a junção individual já existente por identidade e escopo compatível. Atendimentos independentes do mesmo modo, análises sem vínculo individual e passagens Export Repair continuam em Evidências técnicas. O agrupamento se aplica à apresentação e os indicadores continuam usando suas próprias populações de ocorrências. Os nomes de técnicos, as oito colunas e os registros armazenados são preservados.

A população física do Dashboard reutiliza os 11 tipos do catálogo do relatório integrado 2114. Um contrato compara o catálogo do motor com as equivalências da interface, inclusive rótulos bilíngues. O rótulo deve corresponder por inteiro para estabelecer identidade. As câmeras traseiras numeradas e a câmera traseira secundária continuam distintas, assim como tipos desconhecidos com prefixo chinês semelhante. Os rótulos originais, o histórico dos vínculos e os ordinais 3074 continuam auditáveis.

No Chromium, o ensaio abriu todos os cartões. A reprodução passou de 10 para 8 componentes e de 14 para 5 linhas operacionais na peça de seis usos. As 17 observações técnicas foram preservadas. As quatro repetições de PCBA e código da fixture passaram a zero. A prova confere também análise validada, horários, nomes e comentários de intervenções diferentes, distinção entre tipos e Export Repair na auditoria. [Contraprovas RED](https://github.com/pedrokam700/Central-de-Controle-/issues/99#issuecomment-7387557253)

Na investigação do timeout, Chromium confirmou que uma aba ainda pode carregar o shell antigo mesmo quando o `/ready` já responde pela versão nova. O worker mantém o shell instalado até a ativação explícita. O endpoint `/ready` segue direto ao agente e o cliente também precisa de `/health`, capacidades, configuração e leituras locais para conectar. Não houve reprodução do `signal timed out` do posto. O teste confirma a ativação e recarga do shell sem esvaziar IndexedDB ou rascunhos. A qualificação do instalador e a homologação física são etapas distintas. Para diagnosticar eventual repetição no posto, registrar o SHA do frontend, PID do agente e qual requisição expirou, sem expor registros ou credenciais.
