# ReStumbled Mobile 0.73 — R073-001

Projeto de código independente, seguindo a organização nativa da 0.69 e as responsabilidades de rede da 0.56. Base analisada: APK 0.73 enviado pelo proprietário, Unity 2021.3.37f1, IL2CPP metadata 29, versão Android 24527, ARM64 e ARMv7 originais. O módulo novo é ARM64 por escolha de escopo, como na 0.69.

## O que existe
- Manifesto de projeto v2 e hashes da base; script reproduzível que valida o APK e o catálogo de classes/campos/métodos.
- NDK C++17 com entrada JNI, configuração privada validada e snapshot consistente, adaptadores nativos de backend, backbone e Photon usando reflexão IL2CPP com verificação de tipo.
- Bootstrap Java isolado, testes unitários de configuração e instruções de entrega ao builder.
- Referências: [mobile 0.69](https://github.com/asdfadsfasdfaf/old-guys-0.69), [mobile 0.56](https://github.com/asdfadsfasdfaf/old-guys-0.56/tree/main/Mobile056Project), [PC 0.73](https://github.com/asdfadsfasdfaf/projeto-73).

## Estado e limites
Não é um APK reconstruído nem um port completo. A chamada dos adaptadores pelos eventos reais do jogo ainda precisa ser implementada e validada. Sem isso, carregar a biblioteca não muda a rede. Os nomes do catálogo são reais, mas os tipos dos campos e assinaturas devem ser validados no aparelho; o adaptador rejeita tipos inesperados. Nenhum endereço 0.56/0.69 foi copiado. Nenhuma credencial, APK comercial, chave ou endpoint real foi publicado no Git. O pacote de saída sugerido é com.oldguys.mobile073, ainda não aplicado ao manifesto original.

## Validação local
Na raiz do projeto:
```sh
python3 tools/verify_base.py /caminho/stumble-guys-0-73.apk.zip
c++ -std=c++17 -pthread tests/config_test.cpp native/jni/Services/ServiceConfig.cpp -o /tmp/rs073-config-test
/tmp/rs073-config-test
ndk-build NDK_PROJECT_PATH=. APP_BUILD_SCRIPT=native/jni/Android.mk NDK_APPLICATION_MK=native/jni/Application.mk
```
O teste de configuração pressupõe ausência de PrivateConfig.h com credenciais reais. O build Android e o teste em aparelho permanecem pendentes.

Consulte HANDOFF-BUILDER.md para integrar a base ao builder sem tocar nos canais existentes.
