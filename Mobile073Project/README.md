# ReStumbled Mobile 0.73 — R073-003

Projeto nativo independente baseado no APK 0.73 (Unity 2021.3.37f1, IL2CPP 29, ARM64). A estrutura segue a 0.69 e as responsabilidades dos serviços da 0.56.

## Implementação
- Quatro ligações nativas específicas da 0.73: Backend.OnAwake, Backend.Request(BackendRequest), PhotonServerSettings.CloneAppSettings, BackboneHttpClient.Initialize.
- RVAs extraídos da relação token → CodeGenModule → tabela de métodos do ELF. Build ID e 20 bytes de cada prólogo verificados antes da ativação.
- Bootstrap em UnityPlayer.loadNative, no caminho de sucesso de NativeLoader.load, antes da inicialização gerenciada (contador nativo de inicialização, sem invocar APIs que criem o domínio). Falha de inicialização retorna erro ao carregador, não prossegue silenciosamente.
- Backend ajustado independentemente do backbone. Backbone recebe um System.Uri novo no Initialize: serverUri é static readonly e não é modificado.
- Photon aplica o AppId/version/region do proprietário à cópia de AppSettings. Autenticação e applicationId da backbone permanecem nativos.
- Não há polling Unity, nem offsets de outras versões. A configuração permanece fixa no processo; rotação via painel e integração do login Discord ainda precisam ser portadas e testadas.

## Validação
```sh
python3 tools/verify_base.py /caminho/stumble-guys-0-73.apk.zip
python3 tools/verify_lifecycle.py /caminho/stumble-guys-0-73.apk.zip
python3 tools/prepare_overlay.py /caminho/apktool-base
ndk-build NDK_PROJECT_PATH=. APP_BUILD_SCRIPT=native/jni/Android.mk NDK_APPLICATION_MK=native/jni/Application.mk
```

O arquivo original e credenciais não devem ir para Git. O builder deve gerar PrivateConfig.h localmente usando tools/generate_private_config.py. Sem configuração válida, o módulo recusa inicialização. O patch de overlay deve ser aplicado à base original decodificada pelo apktool, não ao APK binário.

Ainda não validado: NDK/Android, presença da libil2cpp no instante de bootstrap, compatibilidade de protocolo da backend/backbone/Photon, login Discord, partida real, torneios e recursos completos da 0.56. Não publicar em canal estável antes de validar. Consulte HANDOFF-BUILDER.md.
