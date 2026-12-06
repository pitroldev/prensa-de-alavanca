<div align="center">

# prensa de alavanca

**Prensa de bancada para gravura em relevo, feita com meia chapa de compensado.**<br>
Imprime uma matriz A5 inteira numa prensada só, com cerca de 500 kgf no prato.

[**Documento interativo**](https://pitroldev.github.io/prensa-de-alavanca/) ·
[**Projeto em PDF**](docs/prensa-de-alavanca-r3-projeto.pdf) ·
[**Pedido de corte**](docs/prensa-de-alavanca-r3-pedido-de-corte.pdf)

![revisão R3](https://img.shields.io/badge/revis%C3%A3o-R3-1f1f1f?style=flat-square)
![projeto: CC BY-SA 4.0](https://img.shields.io/badge/projeto-CC%20BY--SA%204.0-1f1f1f?style=flat-square)
![código: MIT](https://img.shields.io/badge/c%C3%B3digo-MIT-1f1f1f?style=flat-square)

<img src="3d/renders/render-conjunto.webp" alt="A prensa montada, com a alavanca abaixada sobre o prato" width="860">

</div>

> **In English:** an open-source bench-top lever press for relief printmaking (linocut and woodcut), cut from half a sheet of 18 mm plywood. The drawings, the assembly guide and the calculations are written in Brazilian Portuguese.

## O que é

Uma prensa para linóleo e xilogravura que qualquer pessoa com uma furadeira consegue montar. A madeira chega cortada da loja, em retângulos; em casa, só se fura, cola e parafusa.

- **Alavanca simples de 20 para 1.** Cerca de 25 kgf nas mãos viram cerca de 500 kgf no prato, sem engrenagem nem fuso.
- **Só retângulos.** As 37 peças de compensado de 18 mm cabem em meia chapa. Não há encaixes, cortes curvos nem peças torneadas.
- **Um diâmetro de furo.** Os 21 furos saem da mesma broca chata de 3/4 pol., e o aço é uma barra redonda de 3/4 pol. serrada em três pedaços.
- **Prato de lâminas de pé.** Dez lâminas coladas face a face formam um bloco de 3 a 9 vezes mais rígido que o mesmo bloco feito de chapas deitadas, e a pressão chega quase igual a toda a matriz.
- **Fácil de usar.** A alavanca fica aberta sozinha, a matriz e o papel entram numa bandeja com registro, e a prensa não precisa ser presa à bancada.

## Em números

| | |
|---|---|
| Força no prato | cerca de 500 kgf com 25 kgf na empunhadura |
| Pressão num A5 | 1,6 kgf/cm² em média; com o feltro, de 89 % a 111 % da média em toda a matriz |
| Matriz e papel | matriz de até 210 × 148 mm (A5), com 3 a 23 mm de altura; papel de até A4 |
| Tamanho | 970 × 300 × 380 mm com a alavanca abaixada |
| Peso | cerca de 18 kg |
| Madeira | 37 retângulos de compensado de 18 mm, tirados de meia chapa (1600 × 1100 mm) |
| Outros materiais | MDF para a bandeja e os calços, uma barra de aço de 3/4 pol., 110 parafusos de madeira, cola e um feltro de lã |
| Ferramentas | furadeira, broca chata de 3/4 pol., serra de arco, lima e chave de fenda |

## Um ciclo de impressão

<div align="center">
<img src="docs/img/ciclo-de-impressao.gif" alt="Animação de um ciclo: a bandeja é carregada, empurrada até o batente, a alavanca desce e a estampa sai" width="720">
</div>

## O que vem no projeto

<img src="docs/img/paginas.webp" alt="Cinco páginas do projeto: capa, conjunto geral, plano de corte, um passo do guia de montagem e a simulação de pressão">

| Arquivo | Para quê |
|---|---|
| [Documento interativo](https://pitroldev.github.io/prensa-de-alavanca/) | Página única, que abre no navegador. Traz tudo o que está no PDF, mais o vídeo do ciclo e a simulação de esforços com controles. |
| [Projeto em PDF](docs/prensa-de-alavanca-r3-projeto.pdf) | Edição de 57 páginas para imprimir em A4 e encadernar, com capa, sumário e as pranchas em escala. Imprima a 100 %, sem “ajustar à página”. |
| [Pedido de corte](docs/prensa-de-alavanca-r3-pedido-de-corte.pdf) | Três páginas para entregar na madeireira: lista de peças, instruções de corte e os planos de corte do compensado e do MDF. |

O documento tem onze capítulos, que trazem:

- as decisões de projeto, cada uma com o motivo;
- 9 pranchas A4 em escala, no 1º diedro, com legenda;
- lista de corte, plano de corte da chapa, ferragens e ferramentas;
- guia de montagem ilustrado, com 22 passos, uma imagem 3D por passo e esquemas de furação;
- uso e primeiro teste;
- vistas e animação 3D;
- validação geométrica e simulação de esforços (pressão na matriz, aço e madeira).

<p align="center">
<img src="3d/renders/render-aberta.webp" alt="Prensa com a alavanca aberta" width="32%">
<img src="3d/renders/render-explodida.webp" alt="Vista explodida" width="32%">
<img src="3d/renders/render-mecanismo.webp" alt="Prensa em corte, com o mecanismo à mostra" width="32%">
</p>

## Como construir a sua

1. **Mande cortar a madeira.** Leve o [pedido de corte](docs/prensa-de-alavanca-r3-pedido-de-corte.pdf) a uma loja que venda compensado e corte sob medida. Peça também as sobras da chapa, que são usadas na montagem.
2. **Compre o resto.** A lista completa está no capítulo P-04: MDF de 18, 6 e 3 mm, uma barra de aço de 3/4 pol. com 400 mm ou mais, parafusos, arruelas, cola de madeira e feltro de lã.
3. **Separe as ferramentas.** Furadeira, broca chata de 3/4 pol., broca de 3 mm da série longa, escareador, chave de fenda, serra de arco, lima, lixa, esquadro, trena e dois grampos.
4. **Monte.** O guia de montagem (capítulo P-09) tem 22 passos, escritos para quem nunca fez marcenaria.
5. **Teste.** O capítulo P-10 mostra como usar a prensa e como fazer a primeira estampa.

## Como funciona

| Conjunto | Peças | Função |
|---|---|---|
| Berço | longarinas A, travessas B, tampo C, batente O | Mesa da prensa. Sete travessas de pé sob o prato levam a força às longarinas. |
| Torres | torres D, encosto E, pinos L, arruelas M, travas N | Seguram o pivô e fecham o circuito da força com o berço. O encosto mantém a alavanca aberta. |
| Prato | dez lâminas F de pé, face G, eixo K | Bloco rígido de 240 × 180 × 128 mm pendurado no eixo K. |
| Alavanca | braços H (duas camadas cada), travessa I, empunhadura J | Pivô a 40 mm do eixo K e a 800 mm das mãos. |
| Bandeja | bandeja P, tiras de registro S, feltro R, calços Q | Leva matriz, papel e feltro. Os calços, presos sob o prato, acertam a altura da pilha em 36 mm. |

A força que o prato faz para baixo volta pelas torres para cima. A bancada recebe só o peso da prensa e a força das mãos.

## Estado do projeto

O projeto está completo e foi conferido de duas formas. O modelo 3D não tem interferência entre peças em nenhuma posição da alavanca. Na simulação de esforços, a peça mais exigida é o eixo do prato, com 54 % do limite de cálculo a 500 kgf e 86 % a 800 kgf.

O primeiro exemplar ainda não foi construído. A força necessária para imprimir um A5 em relevo, de 300 a 1000 kgf, foi inferida de relatos e de prensas comerciais, e não medida; o documento ensina a medi-la com uma balança de mala na empunhadura.

Se você construir a sua, conte como foi numa [issue](https://github.com/pitroldev/prensa-de-alavanca/issues). Fotos, medidas de força e correções são bem-vindas.

## Para mexer no projeto

Pranchas, modelo 3D, simulação e documentos são gerados por código a partir de um arquivo só, `spec/prensa-r3-geometria.json`. Para mudar uma medida, edite `tools/gera_spec.py` e gere tudo de novo.

<details>
<summary><b>Estrutura do repositório</b></summary>

| Caminho | Conteúdo |
|---|---|
| `docs/` | Os três entregáveis e as imagens deste README. É a pasta publicada no GitHub Pages. |
| `tools/gera_spec.py` | Gera a geometria de referência e confere o plano de corte. Mude as medidas aqui. |
| `spec/prensa-r3-geometria.json` | Geometria de referência, em mm: peças, furos, ferragens, ângulos da alavanca, pilha, plano de corte e hipóteses de cálculo. É lida pelas pranchas, pelo modelo 3D e pela simulação. |
| `tools/draw.py` | Biblioteca de desenho técnico em SVG: tipos de linha da NBR 8403, cotas, chamadas, balões, quadro e legenda. |
| `tools/sheets.py` | As 9 folhas (PA-R3-01 a 09), suas legendas e o plano de corte do MDF. |
| `tools/auditoria.py` | Auditoria automática das folhas: confere cada cota contra o comprimento desenhado e a escala declarada, a série de alturas de texto, a legenda, textos sobrepostos, linhas atravessando texto e nada fora do quadro. Sai com erro se achar problema. |
| `tools/fem.py` | Elementos finitos mínimos: estado plano de tensões, pinos como vigas sobre apoio elástico, vigas e placas sobre base que só comprime. |
| `tools/simulacao.py` | Estática da alavanca, uniformidade da pressão na matriz, aço, juntas, braço, torre, berço e tombamento. Gera `analise/simulacao.json`. |
| `tools/esforcos_html.py`, `assets/simulacao.js`, `assets/simulacao.css` | Seção interativa “Simulação de esforços” do documento. |
| `tools/guia_html.py` | Capítulo “guia de montagem” (P-09): texto dos passos, marcas e setas sobre as imagens e esquemas 2D de furação e posição, com as medidas lidas da especificação. |
| `tools/build_html.py` | Monta o documento interativo (`docs/index.html`): fontes, folhas, tabelas, renders, vídeo, validação e simulação. |
| `tools/build_pdf.py` | Monta a edição impressa em PDF a partir do mesmo conteúdo: capa, sumário com números de página, ficha do projeto, quadros do ciclo no lugar do vídeo, rodapé paginado e contracapa. Confere se as pranchas saíram em escala real. |
| `tools/build_pedido_corte.py` | Monta o pedido de corte: a folha de pedido, o plano de corte do compensado e o plano de corte do MDF. |
| `tools/preview.py`, `tools/preview_sim.py`, `tools/check_html.py`, `tools/check_sim.py` | Geram capturas das folhas, da seção de esforços e o PDF de impressão em `build/`, para conferência. |
| `assets/fonts.css`, `tools/fontes.py` | Space Mono e Inter embutidas em base64. `fontes.py` as extrai dos pacotes fontsource de um projeto Node. |
| `assets/favicon.svg` | Ícone da identidade ~/petro. |
| `3d/scripts/prensa_geom.py` | Modelo 3D gerado a partir do JSON, com furos por booleana. |
| `3d/scripts/validate.py` | Interferências, folgas, massas e varredura da alavanca. Grava `3d/out/validacao.json`. |
| `3d/scripts/build_and_render.py`, `to_webp.py` | Materiais, estúdio e os 4 renders. |
| `3d/scripts/guia.py` | Imagens do guia de montagem: uma por passo, com as peças novas na cor da madeira e o que já foi montado em cinza. Grava `3d/guia/passo-*.png` e `passos.json`, com a posição das marcas e das setas na imagem. |
| `3d/scripts/matriz_gravura.py`, `anim.py`, `video.py` | Animação de um ciclo de impressão (MP4). |
| `3d/out/` | Modelos do Blender (`.blend`) e o resultado da validação. |
| `3d/renders/`, `3d/guia/`, `3d/video/` | Imagens e vídeo embutidos no documento. |

</details>

### Como regenerar

Requisitos:

- Python 3.12 e os pacotes de `requirements.txt` (`pip install -r requirements.txt`). O Playwright usa o Microsoft Edge instalado na máquina (canal `msedge`);
- Blender 5.2 (Cycles; OptiX se houver GPU NVIDIA);
- `ffmpeg` no PATH.

```sh
# 1. geometria e simulação de esforços
python tools/gera_spec.py
python tools/simulacao.py

# 2. modelo 3D, validação, renders e vídeo: os comandos estão no cabeçalho de cada script em 3d/scripts/

# 3. documentos e conferência
python tools/auditoria.py           # pranchas: escala, caligrafia, legenda e leiaute (tem de dar 0 problemas)
python tools/build_html.py          # docs/index.html
python tools/build_pdf.py           # edição impressa (PDF); rode depois do HTML
python tools/build_pedido_corte.py  # pedido de corte para a loja
python tools/preview.py             # build/folhas/*.png
python tools/check_html.py          # build/verificacao/ (telas e impressao.pdf)
python tools/check_sim.py           # build/verificacao/esf-*.png (estados da simulação)
```

### Regras do projeto

- **Uma fonte de verdade.** Pranchas, 3D e simulação leem `spec/prensa-r3-geometria.json`. Ao mudar uma medida:
  1. edite `tools/gera_spec.py` e gere o JSON;
  2. rode a validação no Blender (0 interferências);
  3. rode a simulação, a auditoria das folhas e monte os documentos.
- **Madeira só em retângulos.** Nenhuma peça de madeira é roliça, curva ou encaixada: quem constrói só fura, cola e parafusa.
- **Um diâmetro de furo.** Todos os furos saem da broca chata de 3/4 pol.
- **Guia de montagem.** Os passos existem num lugar só, a P-09 (`tools/guia_html.py`). As seções das folhas (P-05 a P-08) apontam para ele e não repetem instruções. Em toda imagem 3D a prensa aparece inteira no quadro. Ao mudar um passo, rode `3d/scripts/guia.py` (com `--only` para os passos afetados, ou `--so-json` se só as marcas mudaram) e `to_webp.py`.
- **Pranchas:**
  - A4 retrato, margem esquerda de 25 mm e as demais de 7 mm;
  - legenda de 178 × 40 mm;
  - escalas de 1:1, 1:2, 1:5 e 1:10; toda cota confere com a escala declarada na folha;
  - linhas de 0,5 e 0,25 mm;
  - caligrafia na série da NBR 8402 / ISO 3098-0: 2,5 / 3,5 / 5 mm; 1,8 mm só nos nomes de campo da legenda e na lista de peças;
  - nenhuma linha atravessa texto, nada sai do quadro nem invade a legenda.
- **Texto.**
  - O documento é escrito para quem nunca viu o projeto: define os termos que usa (vocabulário em “Como ler”) e não depende de versões anteriores.
  - Toda escolha de projeto tem o motivo declarado no capítulo P-02; uma mudança de projeto atualiza esse capítulo.
  - Português direto, sem frases calcadas no inglês.
- **Identidade visual.** O documento segue a de [pitrol.dev](https://pitrol.dev): Space Mono e Inter, tinta sobre papel, fios de 1 px, raio zero. As pranchas ficam sempre em preto sobre branco.
- **Normas:** NBR 10068, 10582, 10067, 8403, 10126, 8196, 8402, 13272 e 13273, e ISO 5456-2 e 129-1. São referências de apresentação, não certificação.

## Licença

- **Projeto, pranchas, textos, imagens e modelos 3D:** [Creative Commons Atribuição-CompartilhaIgual 4.0](LICENSE) (CC BY-SA 4.0). Você pode construir, modificar, distribuir e vender, desde que cite a autoria e mantenha a mesma licença nas versões derivadas.
- **Código** (`tools/`, `3d/scripts/`, `assets/simulacao.js` e `assets/simulacao.css`): [MIT](LICENSE-CODE).
- **Fontes** Space Mono e Inter, embutidas nos documentos: SIL Open Font License 1.1.

A prensa faz centenas de quilos de força. O projeto é oferecido sem garantia, e quem constrói e usa responde pela própria segurança.

## Autoria

Projeto de **petro cardoso** · [pitrol.dev](https://pitrol.dev)
