import sqlite3
import random
import time
from datetime import date
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS # Necessário para permitir a comunicação com o front-end

# --- DatabaseManager (Classe fornecida pelo usuário, ligeiramente adaptada para uso) ---

class DatabaseManager:
    """Gerencia a conexão e operações no banco de dados SQLite."""
    def __init__(self, db_name="nfe_data.db"):
        self.db_name = db_name
        self.create_tables()

    def create_tables(self):
        """Cria as tabelas notas_fiscais e itens_nota se não existirem."""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS notas_fiscais (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chave_acesso TEXT UNIQUE NOT NULL,
                nome_emitente TEXT,
                cnpj_emitente TEXT,
                endereco_emitente TEXT,
                valor_a_pagar REAL,
                cpf_consumidor TEXT,
                nome_consumidor TEXT,
                data_emissao DATE,
                status TEXT,
                link_original TEXT
            );
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS itens_nota (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fk_nota_id INTEGER NOT NULL,
                nome_produto TEXT,
                quantidade REAL,
                unidade TEXT,
                valor_unitario REAL,
                valor_total_item REAL,
                FOREIGN KEY (fk_nota_id) REFERENCES notas_fiscais (id)
            );
        """)
        conn.commit()
        conn.close()

    def _convert_real_to_float(self, value):
        """Converte strings R$ com vírgula (ex: '64,41') para float (64.41)."""
        if isinstance(value, str):
            try:
                # Remove R$, remove pontos de milhar, substitui vírgula por ponto
                return float(value.replace('R$', '').strip().replace('.', '').replace(',', '.'))
            except ValueError:
                return 0.0
        return float(value)
        
    def get_nfe_by_chave(self, chave: str):
        """Busca se a nota existe no DB por chave de acesso (retorna True/False)."""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM notas_fiscais WHERE chave_acesso = ?", (chave,))
        result = cursor.fetchone()
        conn.close()
        return result is not None
    
    def insert_nfe(self, dados: dict):
        """Insere dados da NF-e (tabela principal + itens) no SQLite."""
        
        chave_acesso = dados.get('Chave de Acesso')
        if not chave_acesso or chave_acesso == 'N/A':
            return False
        
        # A verificação de duplicidade deve ser feita antes de chamar este método (na rota Flask)

        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()

        try:
            # --- 1. Inserir na Tabela PRINCIPAL ---
            valor_a_pagar_float = self._convert_real_to_float(dados.get('Valor a Pagar', '0,00'))
            
            cursor.execute("""
                INSERT INTO notas_fiscais (
                    chave_acesso, nome_emitente, cnpj_emitente, endereco_emitente, 
                    valor_a_pagar, cpf_consumidor, nome_consumidor, data_emissao, status, link_original
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                chave_acesso,
                dados.get('Nome Emitente'),
                dados.get('CNPJ Emitente'),
                dados.get('Endereco Emitente'),
                valor_a_pagar_float,
                dados.get('CPF Consumidor'),
                dados.get('Nome Consumidor'),
                dados.get('data_emissao'),
                'Emitida', # Status fixo após cadastro bem-sucedido
                dados.get('Link Original')
            ))

            fk_nota_id = cursor.lastrowid
            
            # --- 2. Inserir na Tabela SECUNDÁRIA (Itens) ---
            itens = dados.get('Itens da Nota', [])
            for item in itens:
                qtd = self._convert_real_to_float(item.get('Quantidade', '0'))
                vl_unit = self._convert_real_to_float(item.get('Valor Unitário', '0,00'))
                vl_total = self._convert_real_to_float(item.get('Valor Total Item', '0,00'))

                cursor.execute("""
                    INSERT INTO itens_nota (
                        fk_nota_id, nome_produto, quantidade, unidade, 
                        valor_unitario, valor_total_item
                    ) VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    fk_nota_id,
                    item.get('Nome Produto'),
                    qtd,
                    item.get('Unidade'),
                    vl_unit,
                    vl_total
                ))

            conn.commit()
            return True

        except Exception as e:
            print(f"Erro ao inserir dados da NF-e no DB: {e}")
            conn.rollback()
            # Se for Unique constraint error (Chave duplicada), isso é tratado na rota,
            # mas outros erros são reportados aqui.
            return False
        finally:
            conn.close()

# --- Configuração do Flask e Mocks ---

app = Flask(__name__)
CORS(app) # Habilita CORS para todas as rotas
db_manager = DatabaseManager()

def _extract_mock_chave(link: str) -> str:
    """Simula a extração de uma chave de acesso única a partir do link."""
    # Para fins de simulação, a chave será um hash simples do link
    return 'CHAVE' + str(abs(hash(link)))[:10]

def _mock_danfe_data(chave_acesso: str, link_original: str) -> dict:
    """Gera um dicionário de dados mock completos de uma DANFE/NF-e."""
    
    # Gerar dados dinâmicos baseados na chave
    seed = int(chave_acesso.replace('CHAVE', '')) % 1000000 
    random.seed(seed)
    
    emitentes = [
        ("EMITENTE S/A", "11.111.111/0001-11", "Rua Alfa, 100, SP"),
        ("Distribuidora Beta", "22.222.222/0002-22", "Av. Brasil, 500, RJ"),
        ("Comércio Gama LTDA", "33.333.333/0003-33", "Rodovia Sul, KM 10, MG")
    ]
    produtos = [
        ("Produto A", "UN", random.uniform(5.0, 15.0), 1),
        ("Serviço B", "PC", random.uniform(50.0, 150.0), 2),
        ("Material C", "KG", random.uniform(1.0, 5.0), 3)
    ]
    
    emi_nome, emi_cnpj, emi_endereco = random.choice(emitentes)
    
    itens = []
    valor_total = 0.0
    
    # Gera de 1 a 3 itens
    for i in range(random.randint(1, 3)):
        prod_nome, prod_un, prod_vl_unit_base, index = produtos[i % len(produtos)]
        
        quantidade = random.randint(1, 10)
        valor_unitario = round(prod_vl_unit_base * random.uniform(0.9, 1.1), 2)
        valor_total_item = round(quantidade * valor_unitario, 2)
        valor_total += valor_total_item
        
        itens.append({
            'Nome Produto': prod_nome + f" - Lote {index}",
            'Quantidade': str(quantidade).replace('.', ','),
            'Unidade': prod_un,
            'Valor Unitário': f"{valor_unitario:.2f}".replace('.', ','),
            'Valor Total Item': f"{valor_total_item:.2f}".replace('.', ','),
        })

    return {
        'Chave de Acesso': chave_acesso,
        'Nome Emitente': emi_nome,
        'CNPJ Emitente': emi_cnpj,
        'Endereco Emitente': emi_endereco,
        'Valor a Pagar': f"{valor_total:.2f}".replace('.', ','),
        'CPF Consumidor': f"{random.randint(100, 999)}.***.***-{random.randint(10, 99)}",
        'Nome Consumidor': "Consumidor Final",
        'data_emissao': date.today().strftime("%Y-%m-%d"),
        'status': 'Emitida',
        'Link Original': link_original,
        'Itens da Nota': itens
    }

@app.route('/', methods=['GET'])
def index():
    """Rota raiz que serve o HTML da aplicação de cadastro de DANFE."""
    return render_template('teste.html'), 200

@app.route('/api/analisar_links', methods=['POST'])
def analisar_links():
    """
    Simula a rota de análise inicial de links e arquivos.
    Verifica unicidade no DB e formato.
    """
    data = request.get_json()
    links = data.get('links', [])
    files = data.get('files', []) # Recebe apenas o nome dos arquivos (simulação)
    results = []

    # Simula o tempo de processamento
    time.sleep(2) 

    for link in links:
        chave = _extract_mock_chave(link)
        
        # 1. Simulação de checagem de link inválido (Formato)
        if 'invalido' in link.lower():
            results.append({
                'link': link, 
                'podeSerCadastrado': False, 
                'mensagemErro': 'Formato de link inválido ou inexistente.'
            })
            continue

        # 2. Checagem de duplicidade no DB (Chave de Acesso)
        if db_manager.get_nfe_by_chave(chave):
            results.append({
                'link': link, 
                'podeSerCadastrado': False, 
                'mensagemErro': 'Link (Chave de Acesso) já existe na base de dados.'
            })
            continue

        # 3. Link válido para cadastro
        results.append({
            'link': link, 
            'podeSerCadastrado': True, 
            'mensagemErro': ''
        })

    # Adiciona os arquivos simulados
    for file_name in files:
         results.append({ 
            'link': file_name, 
            'podeSerCadastrado': True, 
            'mensagemErro': '' 
        })

    return jsonify(results), 200

@app.route('/api/confirmar_cadastro', methods=['POST'])
def confirmar_cadastro():
    """
    Simula o cadastro final dos links selecionados.
    Executa o parsing (mock) e insere no DB.
    """
    data = request.get_json()
    selected_links = data.get('selectedLinks', [])
    
    links_com_erro = []
    cadastros_sucedidos = 0

    # Simula o tempo de processamento
    time.sleep(3) 

    for link in selected_links:
        chave = _extract_mock_chave(link)
        
        # 1. Checagem de falha de comunicação/parsing (Mock)
        if 'failure' in link.lower():
            links_com_erro.append({
                'link': link,
                'motivo': 'Falha na comunicação externa (SEFAZ) ou erro de parsing.'
            })
            continue
            
        # 2. Geração dos dados da NF-e
        dados_nfe = _mock_danfe_data(chave, link)
        
        # 3. Inserção no Banco de Dados
        if db_manager.insert_nfe(dados_nfe):
            cadastros_sucedidos += 1
        else:
             links_com_erro.append({
                'link': link,
                'motivo': 'Erro interno ao salvar no banco de dados.'
            })

    
    deu_certo = cadastros_sucedidos > 0 and len(links_com_erro) == 0
    mensagem = ''

    if len(links_com_erro) == 0 and cadastros_sucedidos > 0:
        mensagem = f"Sucesso! {cadastros_sucedidos} links cadastrados com êxito."
    elif len(links_com_erro) == len(selected_links):
        mensagem = "Falha total no cadastro. Nenhum link foi cadastrado com sucesso."
    else:
        mensagem = f"Concluído com falhas. {cadastros_sucedidos} links cadastrados, mas {len(links_com_erro)} falharam."
    
    return jsonify({
        'deuCerto': deu_certo,
        'mensagem': mensagem,
        'linksComErro': links_com_erro
    }), 200

if __name__ == '__main__':
    print("--- Servidor Flask para Cadastro de DANFE ---")
    print("Para rodar o servidor, use: python danfe_backend.py")
    print("Acesse a aplicação em: http://127.0.0.1:5000/")
    # O banco de dados 'nfe_data.db' será criado automaticamente.
    # Execute o servidor:
    # app.run(debug=True) # Use este para desenvolvimento
    app.run(host='0.0.0.0', port=5000) 
