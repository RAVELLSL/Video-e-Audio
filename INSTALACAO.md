# Vídeo e Áudio

A página em https://ravellsl.github.io/Video-e-Audio/ chama o serviço Docker em https://video-e-audio-rsl.onrender.com. O diretório de construção é servidor. A origem autorizada no código é https://ravellsl.github.io. REDIS_URL deve apontar para a instância interna do contador. Não publique essa variável.

A API pública aceita uma conversão por vez, com no máximo dez pedidos válidos por dia no total, incluindo tentativas que falhem no YouTube. Virada do dia em Brasília. Limite de dez minutos por vídeo. O contador gratuito em memória pode ser reiniciado se a instância Valkey reiniciar. Quando o contador não responde, a API recusa os pedidos. A janela anônima não altera a cota.

Nos testes de 20/12/2026 o YouTube respondeu HTTP 429 e exigiu confirmação de acesso humano nos dois formatos. Verifique os registros do provedor antes de remover o aviso do site. Nunca envie credenciais ou cookies pessoais à API pública.