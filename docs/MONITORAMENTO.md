# Monitoramento e alertas

Três camadas, da mais simples à mais independente. As duas primeiras funcionam sem nenhuma configuração externa.

| Camada | Detecta | Como avisa | Depende do GitHub Actions? |
|---|---|---|---|
| 1. Alerta de execução (job `monitorar`) | falha de **um coletor** (IPCA, ICTI ou IST); erro do fluxo (coleta/gravação) ou da **publicação do site** | issue `[Alerta] …` com menção ao dono ⇒ e-mail | sim |
| 2. Vigia (`Vigiar atualizações`) | **nenhuma execução concluída em 26 horas** (o GitHub atrasa agendamentos em horas; só um dia inteiro sem execução é problema) | issue `[Alerta] Atualização automática não ocorreu` ⇒ e-mail | sim (outro agendamento) |
| 3. Sinal de vida externo (opcional) | o GitHub Actions **parou de executar** (agendamento desativado, indisponibilidade, repositório sem atividade) | e-mail do serviço externo | **não** |

O fluxo "Atualizar índices" fica **vermelho** quando um coletor falha; o job `monitorar` roda mesmo assim, registra o
problema e abre a issue. Um erro estrutural (instalação, gravação no repositório, publicação) gera o alerta `workflow`;
uma falha só de coletor gera apenas o alerta do coletor, sem duplicidade.

## Como os alertas evitam repetição
* Problema novo → abre **uma** issue (1 e-mail). Cada alerta traz índice, horário (Maceió), motivo resumido e links
  para a execução no GitHub Actions e para os registros no repositório (`data/logs/`).
* Problema que continua → apenas **edita** a issue (edição não envia e-mail).
* Problema resolvido → acrescenta uma nota ao corpo e **fecha** a issue, sem comentário. Nenhum e-mail de sucesso,
  mês novo ou normalização é enviado pelo sistema; só problemas. (O GitHub pode ainda avisar o fechamento a quem está
  inscrito na issue — se isso ocorrer, é configuração da conta, e não do robô.)
* Uma execução ignorada (reserva) ou uma simulação não altera nenhum alerta.
* A ausência de competência nova **não é erro** e não gera alerta: o site apenas mantém a data de “Dados atualizados em” e atualiza “Última verificação na fonte”.

## Configuração (uma vez, ~2 min)
1. **E-mail do GitHub**: em *Settings → Notifications*, mantenha o e-mail ativo para *Participating, @mentions and custom*
   (padrão). A menção na issue é o que garante o envio. Em *Actions*, marque também *Send notifications for failed
   workflows only* para receber o e-mail nativo de fluxos que falhem.
2. **Testar o canal**: *Actions → Vigiar atualizações → Run workflow → teste_de_alerta = abrir*. Você deve receber o
   e-mail “[Alerta] Teste do canal de notificações”. Depois rode de novo com *encerrar*.

## Camada 3 — sinal de vida externo (recomendada, gratuita)
O fluxo de atualização chama uma URL ao terminar. Se a chamada não chegar no horário esperado, o serviço externo avisa
por e-mail — inclusive quando o próprio GitHub Actions não executa nada.

Opção avaliada: [Healthchecks.io](https://healthchecks.io) (plano gratuito: 20 verificações; avisa por e-mail quando
uma verificação passa a “Down”). Passos:
1. Crie a conta e uma verificação com agendamento *Cron* `17 2,8,14,20 * * *` (UTC) e
   *Grace time* de **12 horas** (cobre os atrasos do GitHub). Ative a integração de e-mail.
2. Copie a *ping URL* e salve-a em *GitHub → Settings → Secrets and variables → Actions → New repository secret* com o
   nome **`HEALTHCHECK_URL`**. Não cole essa URL em chats, issues ou arquivos: quem a conhece pode enviar sinais falsos.
3. Pronto: sem o segredo, o passo é ignorado; com ele, cada execução envia sucesso (ou `/fail` se o fluxo falhar).

Alternativa gratuita de monitoramento do **site** (disponibilidade): qualquer monitor HTTP (por exemplo UptimeRobot)
apontando para `…/data/status.json`. Ele detecta o site fora do ar, mas não a ausência de atualização.

## Limites conhecidos
* As camadas 1 e 2 compartilham a infraestrutura do GitHub; só a camada 3 cobre uma parada total do Actions.
* O GitHub informa que agendamentos de repositórios públicos são desativados após 60 dias sem “atividade” e não define
  o termo com precisão. Como o robô grava logs a cada coleta, espera-se que isso não ocorra; o vigia e o sinal externo
  existem justamente para o caso de ocorrer. Para reativar: *Actions → fluxo → Enable workflow*.
* Notificações de execuções agendadas do GitHub vão para quem criou o workflow ou alterou o cron. Por isso o canal
  principal é a issue com menção, que não depende dessa regra.

## Publicação no Pages: nova tentativa automática

O GitHub falha de forma intermitente em `deploy-pages` ("No artifacts named github-pages"). A publicação agora tenta
de novo uma vez, após 45 s, antes de dar o job como falho (e só então o alerta de workflow é aberto).

## Registros (logs)

Não aparecem mais no site. Continuam gravados em `data/logs/` no repositório (público no GitHub).

## Falhas isoladas não geram alerta

Falhas passageiras de rede ou lentidão das fontes (Ipea, Anatel, IBGE) costumam se resolver na execução seguinte.
Por isso:

* Cada requisição tenta até 4 vezes, com esperas de 10 s, 1 min e 2 min.
* Cada índice guarda `falhas_seguidas` em `data/status.json` (zera ao coletar com sucesso).
* `falha_desde` guarda o instante da primeira falha da sequência.
* **Falha que ainda não durou 12 horas** (1ª, 2ª…): nada de issue e nada de e-mail; o fluxo fica verde, com um aviso
  (*warning*) no resumo. O índice é tentado de novo na execução seguinte.
* **Falha que dura 12 h ou mais, com pelo menos 2 falhas seguidas**: abre a issue de alerta e o fluxo fica vermelho
  (e-mail do GitHub).
* Falha de coleta que se repete continua sendo avisada; só o ruído de uma falha única deixou de gerar e-mail.

## Janelas de divulgação (menos consultas às fontes)

Em execuções automáticas (`agendado` e `reserva`), cada índice só é consultado a cada execução quando o próximo mês
deve sair; execuções manuais ignoram a regra. A competência M é divulgada no mês M + defasagem, nos dias da janela
(valores observados em `config.py`):

| Índice | Defasagem | Janela (dias) |
|---|---|---|
| IPCA | 1 mês | 8 a 14 |
| ICTI | 2 meses | 3 a 20 |
| IST | 1 mês | 15 a 25 |

Fora da janela (antes dela, ou depois dela sem a competência ter aparecido), o índice é consultado no máximo uma vez
por dia, para não perder uma divulgação adiantada ou atrasada. Se uma execução inteira dispensar os três índices, ela
termina como "ignorada". Código: `src/indices/janelas.py`.
