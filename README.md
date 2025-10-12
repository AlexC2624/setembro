# 🧾 Sistema de Consulta NF-e Sefaz [![Status do Projeto](https://img.shields.io/badge/Status-Em_Desenvolvimento-yellow)](https://github.com/AlexC2624/setembro)

Sistema especializado para consulta programática de Notas Fiscais Eletrônicas junto ao Sefaz. Desenvolvido para programadores que precisam integrar funcionalidades de consulta fiscal em seus sistemas.

## 🛠 Tecnologias Principais
![Python](https://img.shields.io/badge/Python-3.8%2B-blue?logo=python)
![Flask](https://img.shields.io/badge/Flask-2.0%2B-lightgrey?logo=flask)
![SQLite](https://img.shields.io/badge/SQLite-3-green?logo=sqlite)
![Requests](https://img.shields.io/badge/Requests-2.26%2B-orange?logo=python)
![GitHub](https://img.shields.io/badge/Hosted_on-GitHub-black?logo=github)

## ⚡ Funcionalidades
- 🔍 Consulta direta à API do Sefaz para NF-e
- 💾 Armazenamento local de consultas em banco SQLite
- 🌐 Interface web leve com Flask
- ⚙️ Configuração via variáveis de ambiente
- 📟 Suporte a operações via CLI

## 📋 Pré-requisitos
- Python 3.8+
- Pip (Gerenciador de Pacotes Python)
- Chave de acesso à API do Sefaz

## 🚀 Instalação e Uso
```bash
# Clonar repositório
git clone https://github.com/AlexC2624/setembro.git
cd setembro

# Instalar dependências
pip install -r requirements.txt

# Configurar ambiente (criar arquivo .env)
echo "SEFAZ_API_KEY=sua_chave_aqui" > .env

# Iniciar aplicação
python main.py
```

## 🤝 Como Contribuir
1. Faça um **Fork** do projeto
2. Crie uma Branch (`git checkout -b feature/nova-funcionalidade`)
3. Commit suas Mudanças (`git commit -m 'Adiciona nova funcionalidade'`)
4. Push para a Branch (`git push origin feature/nova-funcionalidade`)
5. Abra um **Pull Request**

## 📄 Licença
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)  
Distribuído sob licença MIT. Veja o arquivo `LICENSE` para mais informações.

## 👨💻 Autor
**Alex Cargnin**  
[![GitHub](https://img.shields.io/badge/GitHub-Profile-black?logo=github)](https://github.com/AlexC2624)
