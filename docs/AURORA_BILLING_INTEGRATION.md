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
