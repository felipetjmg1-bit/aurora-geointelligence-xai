# Integração de monetização: Aurora GeoIntelligence XAI

## Decisão arquitetural

O primeiro canal comercial é pagamento avulso em reais (BRL) via Stripe Checkout hospedado. O usuário compra um pacote de créditos internos e consome créditos ao executar análises. AURORA I.D. na TON permanece uma etapa futura, sem implantação Mainnet e sem custódia de chaves.

## Separação de responsabilidades

1. GeoIntelligence continua CPU-first e responsável por ingestão, processamento, XAI e relatórios com proveniência.
2. Aplicação principal autentica o cliente, valida autorização e chama o billing server-side. A identidade user_id nunca deve ser aceita diretamente do navegador sem validação.
3. Billing cria Checkout Sessions com preço e créditos definidos no servidor; valida webhooks e mantém ledger separado.
4. Antes de iniciar análise paga, a aplicação ainda deverá reservar/debitar créditos de forma transacional e gravar referência da execução. A API deste incremento só consulta saldo; reserva, consumo, estorno e custo por tipo de análise ainda não estão implementados.

## Política inicial de créditos

Não fixar preços nem taxa de conversão crédito/complexidade sem aprovação comercial e medição do custo computacional. O catálogo e a política de consumo são configuráveis. Antes de vender, definir preços finais dos pacotes em BRL, créditos por pacote, custo em créditos por classe de análise, regras de falha/repetição/reembolso e identidade/autenticação dos clientes.

## Estado e controles

Código inicial em billing/. Usa Stripe em modo configurável, com chaves de teste recomendadas. O catálogo exige configuração explícita. Nenhuma cobrança, preço ou produto foi criado nesta etapa.

Não está pronto para produção: integração com login, PostgreSQL, reserva/consumo de créditos, reembolsos/chargebacks, políticas fiscais/termos, monitoramento, deploy e teste ponta a ponta. Manter Stripe em test mode até validar todas as etapas.


## Consumo e devolução de créditos

O serviço expõe endpoints internos protegidos por AURORA_BILLING_SERVICE_TOKEN:

- POST /v1/credits/consume: debita créditos atomicamente antes da execução, exige user_id, analysis_id, credits e request_id idempotente. Retorna HTTP 402 se o saldo for insuficiente.
- POST /v1/credits/refund: devolve uma única vez o valor de uma operação de consumo identificada, para falha confirmada da análise. Não aceita ajuste arbitrário de saldo.
- GET /v1/balance/{user_id} soma compras e operações de consumo/devolução.

A chamada de consumo deve partir exclusivamente do backend autenticado, depois de identificar o usuário e calcular o custo no servidor. O navegador não deve controlar user_id, credits ou o token interno. O backend só deve chamar o reembolso quando confirmar que a análise não foi entregue.

**Ainda não conectado diretamente aos callbacks Gradio/CLI:** o aplicativo atual não oferece identidade de cliente autenticada e não há camada de conta/usuário para associar com segurança uma análise a um comprador. Não cobrar diretamente no callback público até implementar login, autorização, política de custo por análise e tratamento de falhas. O endpoint interno é a fundação para essa integração posterior.
