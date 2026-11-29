# LinkedIn: uma vaga diária para o canal Molina Invest

1. Testar com Buffer em memória: preservar registros em fila, trocar apenas vaga futura de 18:00, persistir texto e mídia antes de enviar, não consumir a mesma pauta duas vezes.
2. Validar o estoque editorial local baseado em vídeos públicos do próprio canal, com link exato de inscrição. Não chamar IA nem ler vídeos por API em produção.
3. Substituir conteúdo apenas nos IDs de 18:00 que a prévia reconciliada planejou e que não têm diário. Renderizar a arte com o caminho já usado pelo worker e salvar catálogos/mídias no registro durável. Não aumentar a fila.
4. Quando as pautas acabarem, continuar usando o estoque geral e contabilizar a reserva de pautas do canal. Executar testes e uma simulação com cópia do estado real sem chamadas de rede ou envio. Abrir PR sem fazer merge.
