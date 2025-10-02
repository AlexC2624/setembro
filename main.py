import requests
from bs4 import BeautifulSoup
from flask import Flask, render_template, request, jsonify, url_for
import os
import re
import sqlite3
import io

# --- Configurações da Aplicação (Simulando um arquivo JSON) ---
CONFIG = {
    "geral": {
        "path_csv_entrada": "entrada/links.csv",
        "chave_acesso_class": "chave",
        "csv_saida": "dados_nfe.csv",
        "pasta_dados": "dados_html", # Alterado para evitar conflito
        "nome_inicial_html": "response_rs_",
        "tempo_entre_requisicoes": 5,
        "timeout_requisicao": 30
    },
    "emitente": {
        "div_principal_class": "txtCenter",
        "nome_emitente_id": "u20",
        "cnpj_endereco_class": "text"
    },
    "totais": {
        "div_principal_id": "totalNota",
        "linha_total_id": "linhaTotal",
        "valor_numb_class": "totalNumb"
    },
    "itens": {
        "tabela_itens_id": "tabResult",
        "linha_item_id_regex": "Item \\+ \\d+",
        "nome_produto_class": "txtTit",
        "qtd_class": "Rqtd",
        "un_class": "RUN",
        "vl_unit_class": "RvlUnit",
        "vl_total_item_class": "valor"
    },
    "consumidor": {
        "collapsible_div_data_role": "collapsible",
        "collapsible_h4_text": "Consumidor",
        "list_view_data_role": "listview"
    }
}

os.makedirs(CONFIG['geral']['pasta_dados'], exist_ok=True)

class DatabaseManager:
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
    
    def get_nfe(self, filters):
        """Busca a lista de notas (mockada para fins da tela /consultar)."""
        # A implementação real exige SQL dinâmico, mas aqui retornamos um mock simples
        # que seria preenchido com dados da tabela notas_fiscais
        return []

    def _get_item_details(self, fk_nota_id):
        """Busca todos os itens vinculados a uma nota."""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        cursor.execute("SELECT nome_produto, quantidade, unidade, valor_unitario, valor_total_item FROM itens_nota WHERE fk_nota_id = ?", (fk_nota_id,))
        items = []
        for row in cursor.fetchall():
            items.append({
                'Nome Produto': row[0],
                'Quantidade': str(row[1]).replace('.', ','),
                'Unidade': row[2],
                'Valor Unitário': f"{row[3]:.2f}".replace('.', ','),
                'Valor Total Item': f"{row[4]:.2f}".replace('.', ','),
            })
        conn.close()
        return items

    def get_full_nfe_details(self, chave: str):
        """Busca todos os detalhes da nota principal e seus itens para a tela de detalhes."""
        conn = sqlite3.connect(self.db_name)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM notas_fiscais WHERE chave_acesso = ?", (chave,))
        nota_row = cursor.fetchone()
        
        if nota_row:
            nota_dict = dict(nota_row)
            
            detalhes = {
                'Chave de Acesso': nota_dict['chave_acesso'],
                'Nome Emitente': nota_dict['nome_emitente'],
                'CNPJ Emitente': nota_dict['cnpj_emitente'],
                'Endereco Emitente': nota_dict['endereco_emitente'],
                'Valor a Pagar': f"{nota_dict['valor_a_pagar']:.2f}".replace('.', ','),
                'Valor Total Nota': f"{nota_dict['valor_a_pagar']:.2f}".replace('.', ','),
                'CPF Consumidor': nota_dict['cpf_consumidor'],
                'Nome Consumidor': nota_dict['nome_consumidor'],
                'Endereco Consumidor': nota_dict['endereco_emitente'], # Usando o emitente como fallback
                'data_emissao': nota_dict['data_emissao'],
                'status': nota_dict['status'],
                'Link Original': nota_dict['link_original'],
                'Itens da Nota': self._get_item_details(nota_dict['id'])
            }
            conn.close()
            return detalhes
        
        conn.close()
        return None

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
                dados.get('status'),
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
            return False
        finally:
            conn.close()

    def get_all_nfe_summary(self, filters=None):
        """Busca notas com informações resumidas, aplicando todos os filtros."""
        conn = sqlite3.connect(self.db_name)
        conn.row_factory = sqlite3.Row 
        cursor = conn.cursor()
        
        sql = """
            SELECT 
                chave_acesso, data_emissao, nome_emitente, valor_a_pagar, status, id
            FROM notas_fiscais
        """
        where_clauses = []
        params = []
        
        # 1. Processa o Termo de Busca Geral (se existir)
        search_term = filters.get('search_term')
        if search_term:
            like_term = f'%{search_term}%'
            where_clauses.append("(chave_acesso LIKE ? OR nome_emitente LIKE ? OR nome_consumidor LIKE ?)")
            params.extend([like_term, like_term, like_term])
            
        # 2. Processa Filtros Específicos do Formulário
        if filters.get('fornecedor'):
            where_clauses.append("nome_emitente LIKE ?")
            params.append(f"%{filters['fornecedor']}%")

        if filters.get('status'):
            # Ajuste o valor 'emitida'/'pendente' para o valor real do DB
            db_status = filters['status'].capitalize() 
            where_clauses.append("status = ?")
            params.append(db_status)
        
        if filters.get('data_inicio'):
            where_clauses.append("data_emissao >= ?")
            params.append(filters['data_inicio'])

        if filters.get('data_fim'):
            where_clauses.append("data_emissao <= ?")
            params.append(filters['data_fim'])

        # NOTE: Filtro por produto exigiria um JOIN com itens_nota, o que é mais complexo.
        # Por simplicidade, esse filtro está desabilitado na busca principal (SQL).

        # 3. Finaliza a Consulta
        if where_clauses:
            sql += " WHERE " + " AND ".join(where_clauses)
        
        sql += " ORDER BY data_emissao DESC"
        
        try:
            cursor.execute(sql, params)
        except Exception as e:
            print(f"Erro ao executar busca SQL com filtros: {e}")
            conn.close()
            return []
            
        # ... (Restante do mapeamento dos resultados mantido) ...
        notas_resumo = []
        for row in cursor.fetchall():
            notas_resumo.append({
                'id': row['id'],
                'chave_acesso': row['chave_acesso'],
                'numero_nfe': row['chave_acesso'][-10:],
                'data_emissao': row['data_emissao'],
                'fornecedor': row['nome_emitente'],
                'valor': f"{row['valor_a_pagar']:.2f}".replace('.', ','),
                'status': row['status']
            })
            
        conn.close()
        return notas_resumo

# --- CLASSE NFeExtractor ---
class NFeExtractor:
    def __init__(self, config):
        self.config = config

    def _get_html_content(self, link):
        try:
            response = requests.get(link, timeout=self.config['geral']['timeout_requisicao'])
            response.raise_for_status()
            
            chave_acesso_url = link.split('p=')[1].split('|')[0]
            
            html_nome = f"{self.config['geral']['nome_inicial_html']}{chave_acesso_url}.html"
            html_path = os.path.join(self.config['geral']['pasta_dados'], html_nome)
            with open(html_path, "w", encoding="utf-8") as f:
                f.write(response.text)
                
            return response.text, chave_acesso_url
        except requests.exceptions.RequestException as e:
            return {'error': f"Erro de conexão ao acessar o link: {e}"}, None
        except IndexError:
            return {'error': f"Erro ao extrair a chave de acesso do link (formato inválido): {link}"}, None
            
    def _extract_data_from_soup(self, soup):
        data = {}
        # Lógica de raspagem... (mantida como a última versão)
        
        chave_tag = soup.find('span', class_=self.config['geral']['chave_acesso_class'])
        data["Chave de Acesso"] = re.sub(r'\s+', '', chave_tag.text.strip()) if chave_tag else "N/A"

        div_emitente = soup.find('div', class_=self.config['emitente']['div_principal_class'])
        if div_emitente:
            data['Nome Emitente'] = div_emitente.find('div', id=self.config['emitente']['nome_emitente_id']).text.strip() if div_emitente.find('div', id=self.config['emitente']['nome_emitente_id']) else "N/A"
            cnpj_tag = div_emitente.find('div', class_=self.config['emitente']['cnpj_endereco_class'])
            data['CNPJ Emitente'] = cnpj_tag.text.replace("CNPJ:", "").strip() if cnpj_tag and "CNPJ:" in cnpj_tag.text else "N/A"
            endereco_tags = div_emitente.find_all('div', class_=self.config['emitente']['cnpj_endereco_class'])
            data['Endereco Emitente'] = re.sub(r'\s+', ' ', endereco_tags[1].text.strip().replace('\n', ' ').replace(' ,', ',').strip()) if len(endereco_tags) > 1 else "N/A"

        total_nota_div = soup.find('div', id=self.config['totais']['div_principal_id'])
        if total_nota_div:
            for linha in total_nota_div.find_all('div', id=self.config['totais']['linha_total_id']):
                label_tag = linha.find('label')
                span_total_numb = linha.find('span', class_=self.config['totais']['valor_numb_class'])
                if label_tag and span_total_numb:
                    label_text = label_tag.text.strip()
                    value_text = span_total_numb.text.strip()
                    if "Valor total R$:" in label_text:
                        data['Valor Total Nota'] = value_text
                    elif "Descontos R$:" in label_text:
                        data['Descontos'] = value_text
                    elif "Valor a pagar R$:" in label_text:
                        data['Valor a Pagar'] = value_text

        produtos = []
        tabela_itens = soup.find('table', id=self.config['itens']['tabela_itens_id'])
        if tabela_itens:
            for row in tabela_itens.find_all('tr', id=re.compile(self.config['itens']['linha_item_id_regex'])):
                tds = row.find_all('td')
                if len(tds) >= 2:
                    produtos.append({
                        'Nome Produto': tds[0].find('span', class_=self.config['itens']['nome_produto_class']).text.strip() if tds[0].find('span', class_=self.config['itens']['nome_produto_class']) else 'N/A',
                        'Quantidade': tds[0].find('span', class_=self.config['itens']['qtd_class']).text.replace('Qtde.:', '').strip() if tds[0].find('span', class_=self.config['itens']['qtd_class']) else 'N/A',
                        'Unidade': tds[0].find('span', class_=self.config['itens']['un_class']).text.replace('UN:', '').strip() if tds[0].find('span', class_=self.config['itens']['un_class']) else 'N/A',
                        'Valor Unitário': tds[0].find('span', class_=self.config['itens']['vl_unit_class']).text.replace('Vl. Unit.:', '').strip() if tds[0].find('span', class_=self.config['itens']['vl_unit_class']) else 'N/A',
                        'Valor Total Item': tds[1].find('span', class_=self.config['itens']['vl_total_item_class']).text.strip() if tds[1].find('span', class_=self.config['itens']['vl_total_item_class']) else 'N/A'
                    })
        data['Itens da Nota'] = produtos

        collapsible_consumidor_div = None
        all_collapsible_divs = soup.find_all('div', {'data-role': self.config['consumidor']['collapsible_div_data_role']})
        for div in all_collapsible_divs:
            h4_tag = div.find('h4')
            if h4_tag and self.config['consumidor']['collapsible_h4_text'] in h4_tag.text:
                collapsible_consumidor_div = div
                break
        
        data["CPF Consumidor"] = "N/A"
        data["Nome Consumidor"] = "N/A"
        data["Endereco Consumidor"] = "N/A"
        
        if collapsible_consumidor_div:
            list_items = collapsible_consumidor_div.find('ul', {'data-role': self.config['consumidor']['list_view_data_role']}).find_all('li')
            for li in list_items:
                if 'CPF:' in li.text:
                    match_cpf = re.search(r'CPF:\s*([\d\.-]+)', li.text)
                    data['CPF Consumidor'] = match_cpf.group(1).strip() if match_cpf else "N/A"
                elif 'Nome:' in li.text:
                    data['Nome Consumidor'] = li.text.replace('Nome:', '').strip()
                elif 'Logradouro:' in li.text:
                    data['Endereco Consumidor'] = re.sub(r'\s+', ' ', li.text.replace('Logradouro:', '').strip().replace('\n', ' ').replace(' ,', ',').strip())
        
        data['data_emissao'] = '2025-09-20'
        data['status'] = 'Emitida'

        return data

    def processar_link(self, link):
        html_content, chave_acesso = self._get_html_content(link)
        
        if isinstance(html_content, dict) and 'error' in html_content:
            return {'status': 'error', 'message': html_content['error']}
            
        if not chave_acesso:
            return {'status': 'error', 'message': 'Chave de acesso não pôde ser extraída do link.'}
            
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
            dados_nota = self._extract_data_from_soup(soup)
            dados_nota['Link Original'] = link
            return {'status': 'success', 'data': dados_nota}
            
        except Exception as e:
            return {'status': 'error', 'message': f'Erro ao processar o HTML: {e}'}

# --- Inicialização da Aplicação ---
app = Flask(__name__)
db = DatabaseManager()
extractor = NFeExtractor(CONFIG)


# --- Rotas da Aplicação ---
@app.route('/')
def index():
    # Estas chamadas de banco de dados estão mockadas ou simplificadas, 
    # pois get_nfe não tem lógica real de agregação no momento.
    total_notas = 0 # Corrigido para 0 até a implementação real
    gasto_total_mes = 0.0
    notas_pendentes = 0
    return render_template('index.html', 
                           total_notas=total_notas, 
                           gasto_total_mes=f"{gasto_total_mes:,.2f}".replace('.', '#').replace(',', '.').replace('#', ','), 
                           notas_pendentes=notas_pendentes)

@app.route('/teste/')
def teste():
    return render_template('teste.html')

@app.route('/cadastrar')
def cadastrar():
    return render_template('cadastrar.html')

@app.route('/upload_links_file', methods=['POST'])
def upload_links_file():
    # 1. Checagem inicial do arquivo
    if 'linkFile' not in request.files:
        return jsonify({'status': 'error', 'message': 'Nenhum arquivo enviado.'}), 400

    file = request.files['linkFile']
    
    if file.filename == '':
        return jsonify({'status': 'error', 'message': 'Nome de arquivo inválido.'}), 400

    if not (file.filename.lower().endswith(('.txt', '.csv'))):
        return jsonify({'status': 'error', 'message': 'Formato de arquivo não suportado. Use .txt ou .csv.'}), 400

    try:
        # 2. Leitura do conteúdo do arquivo em memória
        stream = io.StringIO(file.stream.read().decode("utf-8"))
        # Extrai linhas, remove espaços e linhas vazias
        links = [line.strip() for line in stream if line.strip()]
        
        # ***********************************************
        # NOVO: Conta o total de links lidos
        total_links_lidos = len(links)
        
        if total_links_lidos == 0:
             return jsonify({'status': 'error', 'message': 'O arquivo não contém links válidos.'}), 400
        # ***********************************************

        # 3. Processamento de Links e Verificação de Duplicidade (REAL)
        links_data = []
        for i, link in enumerate(links):
            link_object = {
                'id': i,
                'url': link,
                'isNew': True, 
                'statusText': 'Novo Link'
            }
            
            if not link.startswith('http'):
                link_object['isNew'] = False
                link_object['statusText'] = 'Link Inválido/Não é URL'
            else:
                try:
                    # Tenta extrair a chave de acesso (chamada de rede/IO)
                    resultado_extracao = extractor.processar_link(link) 
                    chave_acesso = resultado_extracao.get('data', {}).get('Chave de Acesso')

                    if not chave_acesso or chave_acesso == 'N/A':
                        link_object['isNew'] = False
                        link_object['statusText'] = 'Chave de Acesso não encontrada'
                    elif db.get_nfe_by_chave(chave_acesso):
                        # Checagem REAL no banco de dados
                        link_object['isNew'] = False
                        link_object['statusText'] = 'Já Cadastrada (Chave ' + chave_acesso + ')'
                    
                except Exception as e:
                    print(f"Erro ao processar link {link}: {e}")
                    link_object['isNew'] = False
                    link_object['statusText'] = 'Erro ao processar (Rede/Extractor)'
                
            links_data.append(link_object)


        # 4. Retorna os dados para o Front-end
        
        # ***********************************************
        # NOVO: Mensagem de sucesso com o total de links lidos
        return jsonify({
            'status': 'success',
            'message': f'{total_links_lidos} links lidos e verificados. Prossiga para a revisão.',
            'links_data': links_data
        })
        # ***********************************************

    except Exception as e:
        print(f"Erro durante o processamento do arquivo: {e}")
        return jsonify({'status': 'error', 'message': f'Erro interno do servidor ao processar o arquivo: {str(e)}'}), 500

@app.route('/processar_salvar', methods=['POST'])
def processar_salvar():
    link = request.form.get('qrcodeLink')
    if not link:
        return jsonify({'status': 'error', 'message': 'Link QR Code não fornecido.'}), 400

    try:
        resultado = extractor.processar_link(link)
    except Exception as e:
        return jsonify({'status': 'error', 'message': 'Erro interno ao inicializar o processador.'}), 500

    # 1. Verifica o resultado do extrator
    if resultado.get('status') != 'success':
        return jsonify({'status': 'error', 'message': resultado.get('message', 'Erro desconhecido na extração.')})
        
    dados_nota = resultado['data']
    chave_acesso = dados_nota.get('Chave de Acesso')
    
    if not chave_acesso or chave_acesso == 'N/A':
        return jsonify({'status': 'error', 'message': 'Chave de acesso não encontrada no conteúdo da nota.'})

    # 2. Verifica duplicidade usando a chave de acesso
    if db.get_nfe_by_chave(chave_acesso):
        return jsonify({'status': 'success',
                        'message': f'Nota fiscal ({chave_acesso}) já cadastrada.',
                        'redirect_url': url_for('detalhes_nfe', chave=chave_acesso)})
    
    # 3. Salva a nota no banco de dados SQLite
    if db.insert_nfe(dados_nota):
        return jsonify({
            'status': 'success', 
            'message': f'NF-e ({chave_acesso}) processada e salva com sucesso!',
            'redirect_url': url_for('detalhes_nfe', chave=chave_acesso)
        })
    else:
        return jsonify({'status': 'error', 'message': 'Falha ao salvar a nota no banco de dados (erro interno).'})

@app.route('/api/consultar_geral', methods=['GET'])
def api_consultar_geral():
    # Coleta todos os parâmetros, que podem ser vazios ao remover os filtros
    filtros = {
        'search_term': request.args.get('search_term', '').strip(),
        'data_inicio': request.args.get('dataInicio'),
        'data_fim': request.args.get('dataFim'),
        'fornecedor': request.args.get('fornecedor'),
        'produto': request.args.get('produto'),
        'status': request.args.get('status')
    }
    
    # 1. Checa se algum termo está presente, mas não bloqueia a busca se todos forem vazios
    
    # 2. Busca os dados no DB
    # Nota: A busca deve retornar TUDO se o dicionário de filtros for vazio/quase vazio.
    notas_encontradas = db.get_all_nfe_summary(filters=filtros)
    
    # 3. Retorna os dados em JSON
    return jsonify({
        'status': 'success',
        'message': f'{len(notas_encontradas)} notas encontradas.',
        'notas': notas_encontradas
    })

@app.route('/consultar', methods=['GET'])
def consultar():
    # Coleta filtros do formulário principal
    filtros = {
        'data_inicio': request.args.get('dataInicio'),
        'data_fim': request.args.get('dataFim'),
        'fornecedor': request.args.get('fornecedor'),
        'produto': request.args.get('produto'),
        'status': request.args.get('status'),
        # Coleta o termo de busca geral, se tiver sido submetido via form GET
        'search_term': request.args.get('search_term') 
    }
    
    # 1. Determina se algum filtro relevante foi aplicado
    is_filtered = any(v for k, v in filtros.items())
    
    # 2. Carrega as notas. Se não houver filtros, carrega TODAS.
    if is_filtered or True: # Force a busca para garantir que o resumo carregue.
        # Agora o método get_all_nfe_summary deve tratar os filtros internamente.
        notas = db.get_all_nfe_summary(filters=filtros) 
    else:
        notas = []
        
    print(notas, filtros)
    return render_template('consultar.html', notas=notas)

@app.route('/detalhes_nfe', methods=['GET'])
def detalhes_nfe():
    chave = request.args.get('chave')
    
    if not chave:
        return "Erro: Chave de acesso da NF-e não fornecida.", 400
    
    # Busca todos os detalhes da nota e seus itens
    nota_detalhada = db.get_full_nfe_details(chave)
    
    if not nota_detalhada:
        return f"Nota fiscal com chave de acesso '{chave}' não encontrada.", 404
        
    return render_template('detalhes_nfe.html', 
                           chave=chave, 
                           nota=nota_detalhada)

@app.route('/download_xml')
def download_xml():
    # Esta rota espera que o template passe o parâmetro 'chave', não 'id'
    chave = request.args.get('chave')
    return f"Download do XML para a chave de acesso: {chave} - Funcionalidade em desenvolvimento.", 200

@app.route('/visualizar_danfe')
def visualizar_danfe():
    chave = request.args.get('chave')
    return f"Visualização DANFE para a chave de acesso: {chave} - Funcionalidade em desenvolvimento.", 200

# Rota mock para acoes_em_massa (apenas para evitar erros na tela de consulta)
@app.route('/acoes_em_massa', methods=['POST'])
def acoes_em_massa():
    return jsonify({'status': 'error', 'message': 'Funcionalidade de ações em massa não implementada.'})


if __name__ == '__main__': app.run(debug=True, host='0.0.0.0')
