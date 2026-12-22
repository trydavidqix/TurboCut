# Instalador do TurboCut para Windows

[English](#english) · [Início](../../README.pt-BR.md)

Abra **TurboCut-Setup.exe** e escolha a pasta de destino. O padrão é **%LOCALAPPDATA%\TurboCut**. O assistente começa em português do Brasil e oferece inglês. Ele usa uma instalação compatível do Python quando encontra uma. Se forem necessários, baixa Python e FFmpeg pelo WinGet. Depois instala as dependências na pasta `.venv` e baixa o modelo de fala em português.

Abra o TurboCut pelo menu Iniciar. O atalho inicia o painel local no navegador. Se a porta padrão já estiver em uso, essa instalação usa outra porta local livre. Uma instalação nova tem sua própria biblioteca. Suas gravações e configurações de uma cópia existente continuam onde estão.

O desinstalador remove o atalho e os arquivos distribuídos pelo instalador. Os dados, configurações e o ambiente Python do TurboCut ficam na pasta de instalação. O pacote é produzido localmente sem certificado de assinatura.

## Compilar

Instale o [NSIS](https://nsis.sourceforge.io/Download) e, da raiz do repositório, rode:

```powershell
winget install --id NSIS.NSIS --exact
.\deploy\windows\build.ps1
```

O resultado fica em `dist\TurboCut-Setup.exe`. Para escolher outro caminho, use `-OutputPath`. O instalador inclui os termos do NSIS. Dependências e modelos são obtidos separadamente durante a preparação.

## English

Open **TurboCut-Setup.exe**, select English in the language picker and choose an installation folder. The default is **%LOCALAPPDATA%\TurboCut**. The wizard prepares Python and FFmpeg through WinGet if needed, installs application dependencies and downloads the Brazilian Portuguese speech model. Switch the app itself to English under **Configurações → Idioma → Inglês**.

Use the **TurboCut** Start menu shortcut to open the dashboard. Each installation keeps its own settings and media. Uninstalling removes the shortcut and distributed program files and keeps the data, settings and Python environment. The locally built installer is unsigned.

Build with `.\deploy\windows\build.ps1` after installing NSIS. The output is `dist\TurboCut-Setup.exe`.
