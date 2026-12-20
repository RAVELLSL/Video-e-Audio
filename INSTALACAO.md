# Sintonia Downloads

Publique index.html na pasta desejada da origem do GitHub Pages. Para um projeto novo, em Settings → Pages escolha Deploy from a branch, main e / (root). Se o site já existe, use uma subpasta e mantenha a configuração atual.

## Serviço privado de conversão
Em um host Docker com HTTPS, use servidor/ como diretório de construção. Configure as variáveis no painel privado do host.

- PAGES_ORIGIN recebe a origem da página, por exemplo https://ravellsl.github.io sem nome do repositório ou caminho.
- DOWNLOAD_TOKEN recebe uma chave aleatória, gerada por exemplo com openssl rand -hex 32. Nunca publique a chave no GitHub.
- PORT é opcional e vale 8080 por padrão.

Para construir na pasta servidor, execute docker build -t sintonia . e depois docker run --rm -p 127.0.0.1:8080:8080 -e PAGES_ORIGIN -e DOWNLOAD_TOKEN sintonia com as duas variáveis exportadas. Configure um proxy HTTPS com tempo de espera suficiente para a conversão. Defina limites de CPU, memória e espaço temporário no host.

Na página, informe a origem HTTPS do serviço sem /baixar e a chave. Use somente um servidor de confiança. O navegador envia o link e a chave a esse serviço. O formulário não grava a chave no código.

Um processamento por vez, até 30 minutos por vídeo e limite solicitado de 500 MB por fluxo. Use arquivos pequenos, pois o navegador recebe o resultado em memória. Restrições do YouTube ou do provedor podem impedir downloads. Somente conteúdo autorizado e público. O serviço pode gerar custos de hospedagem e tráfego.
