# Oferta comercial inicial — Aurora GeoIntelligence XAI

**Status:** preço de R$ 497,00 aprovado pelo responsável para preparar a oferta-piloto. A oferta ainda não está publicada nem disponível para compra; depende de checkout, aceite contratual, verificação de licença e validação operacional.

## Serviço de entrada

### Piloto de diagnóstico geoespacial exploratório de uma cena

A Impulso Digital executa uma análise técnica exploratória de uma área de interesse, utilizando imagens Sentinel-2 L2A disponíveis publicamente ou arquivos fornecidos pelo cliente com autorização de uso.

**Gate obrigatório de licenciamento de dados**\n- Antes de qualquer entrega paga, registrar a licença aplicável ao arquivo efetivamente processado e guardar a fonte/identificador.\n- A execução de referência de 30/12/2026 encontrou licença individual ausente e coleção STAC marcada como proprietary, apesar de o aviso legal oficial do Copernicus permitir uso aberto dos dados Sentinel. Não reutilizar essa cópia/coleção em entrega comercial até reconciliar a licença do intermediário; preferir acesso oficial Copernicus quando necessário.\n\n**Escopo-piloto limitado**
- Uma área de interesse (AOI), delimitada por polígono ou coordenadas.
- Uma cena Sentinel-2 L2A ou um GeoTIFF fornecido pelo cliente, com autorização e licença verificadas.
- Inspeção de raster/GeoTIFF e, quando as bandas e metadados permitirem, cálculo de índices espectrais exploratórios.
- Verificação de metadados, CRS, resolução, nodata, máscaras de qualidade e proveniência.
- Relatório técnico com parâmetros, limitações, fontes e hashes disponíveis.
- Arquivos derivados e tabelas somente quando efetivamente produzidos e aprovados na checagem técnica.
- Uma rodada de correções factuais no relatório.
- Não inclui comparação temporal entre duas datas nesta oferta inicial.

**Prazo indicativo:** 7 a 10 dias úteis após aceite, recebimento dos dados/autorizações e confirmação de que as cenas são tecnicamente compatíveis. Indisponibilidade de fonte pública, nuvens, diferenças de datas ou incompatibilidade de grade podem alterar o prazo ou reduzir o escopo.\n\n**Limite de evidência atual:** a execução pública arquivada em 30/12/2026 comprovou aquisição e processamento de uma única cena Sentinel-2. Ela não comprova, por si só, a entrega de comparação temporal completa. Antes de aceitar um trabalho com duas datas, validar ambas as cenas, a licença de cada fonte, o co-registro e o fluxo ponta a ponta. Se isso não for possível, oferecer apenas inspeção de uma cena ou diagnóstico de compatibilidade, com preço e escopo ajustados.

**Preço-piloto aprovado:** R$ 497,00 por estudo dentro do escopo-piloto limitado acima. Valor aprovado para preparação da oferta em modo de teste; não significa que o checkout esteja publicado, que haja cliente contratado ou que exista receita recebida.

**Pagamento proposto:** pagamento único antecipado de R$ 497,00 via Stripe Checkout hospedado, inicialmente em modo de teste. Ativar modo live somente após aprovação expressa, revisão fiscal/jurídica, validação ponta a ponta e confirmação dos dados de repasse. Emitir documento fiscal conforme enquadramento tributário e orientação contábil aplicável. Não iniciar processamento de dados privados antes do aceite e da confirmação do sinal.

## O que o cliente recebe

1. Resumo executivo com objetivo, área, período e fontes.
2. Relatório técnico em PDF/Markdown e JSON de proveniência, conforme saída efetivamente gerada.
3. GeoTIFFs derivados e tabelas, quando produzidos pelo fluxo contratado.
4. Inventário de limitações, incertezas e condições de reprodução.
5. Reunião remota de apresentação de até 45 minutos.

## Limites que devem constar na proposta

- O agrupamento MiniBatchKMeans é exploratório e não atribui classes temáticas validadas.
- NDVI/NDWI/NBR são índices espectrais e não provam causalidade, desmatamento, contaminação, degradação ou recuperação ambiental.
- Comparação com MapBiomas é concordância/diferença entre produtos cartográficos, não verdade de campo.
- Não há acurácia científica independente, certificação ambiental ou garantia de detecção.
- Não inclui vistoria de campo, laudo de engenharia, parecer jurídico, licenciamento, perícia, responsabilidade técnica regulamentada, imagens comerciais de alta resolução ou compra de dados.
- Não inclui monitoramento contínuo nem SLA.
- Dados, resultados e conclusões dependem de qualidade, licença, resolução, datas e adequação das entradas.

## Fora do escopo inicial

- Classificação temática ou detecção automática de eventos sem dados rotulados e validação independente.
- Acesso a dados STAR.VISION ou a sistemas de terceiros sem autorização formal e integração testada.
- Hospedagem pública com dados de clientes, autenticação multiusuário ou portal de clientes.
- Processamento de arquivos que excedam os limites do ambiente de execução sem orçamento e teste prévios.
- Qualquer venda, oferta ou promessa de retorno associada ao token AURORA I.D.

## Serviços futuros, não ofertar como disponíveis ainda

- Prova de conceito customizada com fontes, sensores e protocolo de validação específicos: orçamento após diagnóstico.
- Monitoramento recorrente: somente depois de teste operacional, capacidade de atendimento, retenção de dados, segurança e SLA definidos.

## Critério de aceite

A contratação só é aceita quando objetivo, AOI, datas, fontes, entregáveis, prazo, preço, forma de pagamento, permissões de uso e limitações estiverem registrados por escrito.
