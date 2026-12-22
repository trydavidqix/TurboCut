# Modelos de reconhecimento de fala / Speech models

## Português do Brasil

Em **Configurações → Modelos de fala**, baixe **Português do Brasil**. Você também pode preparar o modelo no terminal com `python -m studio.fetch_model pt`. O download tem aproximadamente 487 MB e fica na pasta de modelos do TurboCut. Ao adicionar um vídeo ou configurar um canal, escolha **Português do Brasil** em **Idioma falado**. Em **Idioma das legendas**, escolha **Como foi falado** para manter a fala original ou **Português do Brasil** para traduzir de outro idioma com um provedor de IA configurado.

O reconhecimento local usa o [Parakeet TDT 0.6B v3, da NVIDIA](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3), convertido para ONNX e quantizado em int8 pela [equipe sherpa-onnx / k2-fsa](https://k2-fsa.github.io/sherpa/onnx/pretrained_models/offline-transducer/nemo-transducer-models.html). O modelo e sua conversão são licenciados sob [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). O TurboCut baixa o arquivo publicado pelos mantenedores, verifica o SHA-256 antes de extrair e usa os pesos sem modificações adicionais.

A NVIDIA informa que a parte em português do treinamento usou português europeu. Em duas amostras sintéticas com vozes brasileiras distintas, o modelo transcreveu português com acentos, pontuação e expressões como “bora”, e entregou tempos por palavra. Em uma frase, expandiu “pro” para “para o”. A escolha do modelo oficial se baseou nesses testes, na origem verificável e no tamanho menor do download. O teste não mede precisão para todos os sotaques, ruído, gírias ou áudio de transmissão.

Para usar português com um serviço de transcrição separado, inclua `pt` em `TURBOCUT_ASR_LANGS` nesse serviço. No modo local, a transcrição é feita na máquina que roda o TurboCut.

## English

Download **Brazilian Portuguese** in **Settings → Speech models**, or run `python -m studio.fetch_model pt` to prepare it in advance. The download is about 487 MB. Select **Brazilian Portuguese** as the spoken language for a video or channel. Keep **As spoken** for captions in the original language, or select **Brazilian Portuguese** to translate captions from another language using a configured AI provider.

Portuguese recognition uses [NVIDIA Parakeet TDT 0.6B v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3), converted to ONNX and quantized to int8 by [sherpa-onnx / k2-fsa](https://k2-fsa.github.io/sherpa/onnx/pretrained_models/offline-transducer/nemo-transducer-models.html). The weights and conversion are under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). TurboCut checks the publisher's artifact against a pinned SHA-256 before extraction and applies no further changes to the weights.

NVIDIA reports European Portuguese training data. Two synthetic Brazilian voice samples produced accented, punctuated text and word timing. The model recognized vocabulary like “bora” and expanded “pro” to “para o” in one sentence. The sample is a compatibility check, with no claims about accuracy across accents, noise, slang or live audio.

If you run a separate speech worker, include `pt` in its `TURBOCUT_ASR_LANGS` setting. In local mode, recognition runs on the machine hosting TurboCut.
