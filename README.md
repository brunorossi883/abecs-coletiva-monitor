# Monitor Automático — Coletiva Trimestral da Abecs (v3)

Sistema em Python para monitorar diariamente calendários oficiais do setor financeiro/meios de pagamento e do Banco Central, calcular automaticamente a melhor data para a coletiva trimestral da Abecs (às 10h), avançar automaticamente para o próximo trimestre assim que a data da coletiva passar, gerar a página HTML com identidade visual da Abecs e notificar apenas quando houver alteração.

## Novidades desta versão (v3)

1. **Coleta automática diária (`src/coletores.py`):**
   - Consulta as fontes oficiais cadastradas (BCB Copom, estatísticas/relatórios do BCB, IBGE, CMN e páginas de RI das empresas do setor), extrai datas reais divulgadas nas páginas públicas e atualiza `data/eventos_oficiais.json` automaticamente **sem inventar ou supor datas**.
   - Agendamento no GitHub Actions configurado para rodar **todos os dias** (`cron: "30 11 * * *"` — 08h30 de Brasília).
2. **Virada automática de trimestre pós-coletiva (`src/ciclo_trimestral.py`):**
   - Assim que a data recomendada da coletiva (ou o último dia útil do mês-alvo, caso não houvesse data limpa) fica no passado em relação à data atual (fuso America/Sao_Paulo), o sistema avança automaticamente para o **próximo trimestre** (`4T26` -> `1T27` -> `2T27` -> `3T27` -> `4T27`...), redefine o mês-alvo (2º mês após o encerramento do trimestre), reseta os status para consulta oficial do novo ciclo e reinicia o monitoramento.
3. **Datas de preparação da coletiva logo após o calendário:**
   - Calcula e exibe em lista logo abaixo do calendário mensal:
     - **Data final de input das bandeiras:** último dia útil do mês anterior ao da coletiva (considerando feriados nacionais, estaduais de SP, municipais de São Paulo, Carnaval, Quarta-feira de Cinzas e Corpus Christi).
     - **Data final de validação das bandeiras:** 2 dias úteis após o input das bandeiras.
     - **Data de entrega dos materiais (press release + apresentação):** 3 dias úteis após o input das bandeiras.
