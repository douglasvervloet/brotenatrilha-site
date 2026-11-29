<#
Guarda o token do Instagram como segredo do GitHub (INSTAGRAM_TOKEN) para o robô das fotos do site. Rode UMA vez, no seu PowerShell
(não pelo Claude); o token é pedido sem aparecer na tela e não vai para arquivo nenhum:

  pwsh -File ferramentas\instagram_token.ps1

Como gerar o token (conta profissional @brotenatrilha), no painel da Meta (developers.facebook.com > Meus apps):
  1. Criar app > tipo "Negócios" (ou "Outro"), nome livre. Adicionar o produto "Instagram" > "API configuration with Instagram login".
  2. Em "Generate access tokens": "Add account" > entrar com @brotenatrilha > "Generate token" e copiar o token (já é o de 60 dias).
  3. Rodar este script e colar o token.
O robô renova o token todo dia; se ele passar 60 dias sem renovar (robô parado), gere outro e rode este script de novo.
Precisa do GitHub CLI (gh) já logado.
#>
param([string]$Repo = "douglasvervloet/brotenatrilha-site")
$ErrorActionPreference = 'Stop'
$seguro = Read-Host -AsSecureString "Cole o token do Instagram"
$token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($seguro)).Trim()
if (-not $token) { throw 'Nenhum token colado.' }
# Confere antes de guardar: o token tem de ser de uma conta que a API reconhece
$eu = Invoke-RestMethod -Uri "https://graph.instagram.com/me?fields=username&access_token=$([uri]::EscapeDataString($token))"
Write-Host "Token da conta @$($eu.username)."
$token | gh secret set INSTAGRAM_TOKEN --repo $Repo
Write-Host "Pronto: segredo INSTAGRAM_TOKEN guardado em $Repo."
Write-Host "Teste no GitHub: Actions > Fotos do Instagram > Run workflow."
