# Vídeo do pitch: o alerta chega antes da água

Motion graphic de 38 s (1920×1080, 30 fps) feito em [Remotion](https://www.remotion.dev), com o desenho do mapa da plataforma.

A história:
1. O Arroio Pelotas se desenha da Serra dos Tapes até o São Gonçalo. A água corre rio abaixo, e o cartão do perfil mostra que o arroio desce 455 m em 104 km.
2. Chove forte no alto da bacia. A estação da zona rural sobe com os dados reais de 16/08/2026.
3. Quando a estação de cima passa de 80 cm acima do normal, a ponte da Av. Adolfo Fetter recebe o alerta de perigo. A zona de aviso (vermelha tracejada) se abre na cidade.
4. A cheia desce o arroio, que fica mais largo e mais escuro onde a água subiu, e chega à cidade horas depois. A mancha azul ocupa a zona de aviso.
5. Mensagem final: "O alerta chegou 9 horas antes da água".

## Comandos

```bash
npm i                                                    # dependências
npm run dev                                              # Remotion Studio (http://localhost:3000)
npx remotion render ArroioPelotas out/arroio-pelotas.mp4 # MP4 final
node scripts/quadros.mjs 150 560 960                     # alguns quadros em out/quadros/
```

Os dados do mapa vêm do script `scripts/preparar_dados.py`, que grava `src/dados/mapa.json`. Para gerá-los de novo, rode na raiz do repositório:

```bash
.venv/bin/python video/scripts/preparar_dados.py
```

## O que é real e o que é suposição

- **Zona rural:** a chuva e o nível são reais, da estação DC-RS / ANA 88851000 em 16/08/2026.
- **Cidade:** é previsão do sistema. A curva da estação desce o arroio com um atraso fixo.
- **Mancha:** a mesma conta da plataforma (altura acima do fundo do canal, LIDAR 2015, 5 m), feita no curso baixo do arroio.

Duas suposições podem ser mudadas nas props da composição, no Studio ou em `src/Root.tsx`:

| Prop | Padrão | O que é |
|---|---|---|
| `horasAteCidade` | 10 | horas que a cheia leva da estação da zona rural até a ponte |
| `nivelPrevistoCidade` | 2 | subida prevista na cidade (m): 0,5 a 3,0, um dos níveis da mancha |

Os cartões (perfil, relógio, alertas, mensagem e créditos) podem ser movidos e ajustados no Studio. O mapa, o rio, a chuva e os sensores saem dos dados e são editados no código: `src/historia.ts` tem o roteiro (relógio, câmera e cheia).
