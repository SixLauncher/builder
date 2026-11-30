# builder

Compila, para o SixLauncher, os dois backends que ele roda, um para cada tipo de placa de vídeo:

| Placa | Backend | Repositório |
|---|---|---|
| AMD e outras | ScarlettPort (`scarlett.exe`) | [SixLauncher/ScarlettPort](https://github.com/SixLauncher/ScarlettPort) |
| NVIDIA | VIctory-NVIDIA (`victory.exe`) | [SixLauncher/VIctory-NVIDIA](https://github.com/SixLauncher/VIctory-NVIDIA) |

O SixLauncher escolhe sozinho qual instalar e usar pela placa do jogador. Roda no Railway como cron,
**a cada 3 horas**.

A cada execução (`builder/build.py`):

1. pega só os dois repositórios de `BUILT`: `SixLauncher/ScarlettPort` e `SixLauncher/VIctory-NVIDIA`
   (o fork do SixLauncher do `trustno1-coder/VIctory-NVIDIA`); nenhum outro é observado;
2. descobre o tipo de cada um pelo branch padrão: árvore do VIctory (`apps/victory/Cargo.toml`) ou
   do ScarlettPort (`engine/apps/scarlett/Cargo.toml`, compilado em `engine/` com
   `--features diagnostics`); um repositório arquivado ou fora do ar é pulado, com o motivo;
3. compila o commit mais novo para Windows a partir do Linux com
   [cargo-xwin](https://github.com/rust-cross/cargo-xwin) (`x86_64-pc-windows-msvc`), com o
   toolchain que o próprio repositório fixa. Um repositório e commit já publicados não são recompilados;
4. passa o resultado no VirusTotal (`builder/virustotal-scan.py`). Se o programa principal for
   marcado, a build não é publicada; um programa extra marcado sai do pacote, fica registrado em
   `dropped` no manifesto, e o resto é publicado;
5. publica cada build como `.tar.gz` na release `runtimes` deste repositório, depois os
   manifestos, e apaga os arquivos que eles não citam mais.

O pacote do ScarlettPort leva `scarlett.exe` e a pasta `D3D12/` com o Agility SDK 1.614.1 da
Microsoft (pacote NuGet fixado por versão e SHA-256, `AGILITY` em `builder/build.py`), de onde o
runtime carrega o D3D12 no Windows.

Dois manifestos: o `runtimes-v2.json` lista as duas builds (`scarlett`, `victory`, e
`recommended: "scarlett"`); o `runtimes.json` mantém o formato que os launchers anteriores ao
ScarlettPort leem, só com o VIctory, porque eles recusam um manifesto com uma família que não
conhecem. Cada build diz em `card` para qual placa ela é. Alguns forks deixam fora do repositório
dados que o próprio setup deles baixa (as tabelas BCPack em
`crates/victory-formats/src/bcpack-tables.bin`): quando a pasta existe e o arquivo falta, o builder
baixa a cópia do commit fixo do Marvisak/VIctory e confere o SHA-256 antes de compilar (`SUPPLIED`
em `builder/build.py`).

## Segurança

O código dos projetos é de terceiros. Por isso ele é compilado pelo usuário sem privilégios `build`,
com o ambiente limpo (nenhum segredo do serviço chega aos `build.rs`), e todo processo dele é
encerrado ao fim de cada build. O que é verificado, empacotado e enviado fica numa pasta só do root.

## Implantar no Railway

1. **New Project → Deploy from GitHub repo** → este repositório. O Railway lê o `railway.json`:
   build pelo `Dockerfile`, cron `0 */3 * * *` (UTC) e sem reinício automático.
2. Em **Variables**:
   - `GITHUB_TOKEN`: token *fine-grained* só deste repositório, com **Contents: Read and write**
     (cria a release e envia os arquivos);
   - `VT_API_KEY` (opcional): chave do VirusTotal; sem ela as builds saem com verdict `skipped`;
   - opcionais: `MAX_NEW_BUILDS` (4 por execução), `BUILD_TIMEOUT` (3600 s).
3. A primeira imagem demora (Rust, cargo-xwin e o SDK do Windows ficam dentro dela). Ao baixar o
   CRT e o SDK, o cargo-xwin aceita a licença da Microsoft para eles.

Para testar sem publicar: `DRY_RUN=1` (imprime o `runtimes-v2.json`).

O SixLauncher baixa de
`https://github.com/SixLauncher/builder/releases/download/runtimes/runtimes-v2.json`, e as versões
anteriores ao ScarlettPort, de `.../runtimes.json` (trocável com `SIXLAUNCHER_RUNTIMES_URL`).

## Testes

```
python3 -I -m unittest discover -s builder
```
