# APK-base mobile 0.56

O Builder consulta `mobile056/base/manifest.json` neste repositório antes de **Testar update local** e **Publicar update para todos**. O manifesto só deve existir quando houver um APK-base completo e validado em uma Release deste repositório. Mudar código ou imagens no Git, sem gerar o APK-base, não altera o jogo instalado.

Depois de montar e testar uma base nova, use `tools/publish-mobile056-base.ps1 -ApkPath <caminho> -AaptPath <caminho-do-aapt.exe> -ApksignerPath <caminho-do-apksigner.bat>` em um checkout limpo de `main`. O script confere pacote, assinatura, tamanho e hash, envia o APK como asset de uma Release e atualiza o manifesto. Não coloque o APK grande no histórico Git.

O Builder confere o SHA-256 antes de substituir a base local. No teste local, ele compila e instala só no celular do proprietário. Em **Publicar para todos**, gera e publica um APK final contendo a mesma base. Os jogadores recebem a atualização ao abrir o jogo pelo atualizador existente.
