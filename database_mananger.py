import sqlite3
import os

class DatabaseManager:
    """
    Classe para gerenciar a conexão e as operações no banco de dados SQLite3.
    As operações incluem criar a tabela, inserir, consultar e excluir notas fiscais.
    """
    def __init__(self, db_name='nfe.db'):
        self.db_name = db_name
        self.conn = None
        self.cursor = None

    def connect(self):
        """
        Estabelece a conexão com o banco de dados.
        """
        try:
            self.conn = sqlite3.connect(self.db_name)
            self.cursor = self.conn.cursor()
            print(f"Conexão com o banco de dados '{self.db_name}' estabelecida com sucesso.")
        except sqlite3.Error as e:
            print(f"Erro ao conectar ao banco de dados: {e}")

    def disconnect(self):
        """
        Fecha a conexão com o banco de dados.
        """
        if self.conn:
            self.conn.close()
            print(f"Conexão com o banco de dados '{self.db_name}' fechada.")

    def create_table(self):
        """
        Cria a tabela 'notas_fiscais' se ela ainda não existir.
        Os campos foram definidos com base nas informações que discutimos.
        """
        try:
            self.connect()
            sql_create_table = """
            CREATE TABLE IF NOT EXISTS notas_fiscais (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chave_acesso TEXT NOT NULL UNIQUE,
                data_emissao TEXT NOT NULL,
                valor_total REAL NOT NULL,
                fornecedor TEXT NOT NULL,
                status TEXT NOT NULL,
                cpf_cnpj_destinatario TEXT NOT NULL
            );
            """
            self.cursor.execute(sql_create_table)
            self.conn.commit()
            print("Tabela 'notas_fiscais' verificada/criada com sucesso.")
        except sqlite3.Error as e:
            print(f"Erro ao criar a tabela: {e}")
        finally:
            self.disconnect()

    def insert_nfe(self, chave_acesso, data_emissao, valor_total, fornecedor, status, cpf_cnpj_destinatario):
        """
        Insere uma nova nota fiscal na tabela.
        Evita a inserção de chaves de acesso duplicadas.
        """
        try:
            self.connect()
            sql_insert = """
            INSERT INTO notas_fiscais (chave_acesso, data_emissao, valor_total, fornecedor, status, cpf_cnpj_destinatario)
            VALUES (?, ?, ?, ?, ?, ?);
            """
            self.cursor.execute(sql_insert, (chave_acesso, data_emissao, valor_total, fornecedor, status, cpf_cnpj_destinatario))
            self.conn.commit()
            print(f"Nota fiscal '{chave_acesso}' inserida com sucesso.")
            return True
        except sqlite3.IntegrityError:
            print(f"Erro: A nota fiscal com a chave '{chave_acesso}' já existe no banco de dados.")
            return False
        except sqlite3.Error as e:
            print(f"Erro ao inserir a nota fiscal: {e}")
            return False
        finally:
            self.disconnect()

    def get_nfe(self, filters=None):
        """
        Consulta notas fiscais com base em filtros.
        O dicionário 'filters' pode conter 'data_inicio', 'data_fim', 'fornecedor', 'status'.
        """
        self.connect()
        query = "SELECT * FROM notas_fiscais WHERE 1=1"
        params = []
        
        if filters:
            if 'data_inicio' in filters and filters['data_inicio']:
                query += " AND data_emissao >= ?"
                params.append(filters['data_inicio'])
            if 'data_fim' in filters and filters['data_fim']:
                query += " AND data_emissao <= ?"
                params.append(filters['data_fim'])
            if 'fornecedor' in filters and filters['fornecedor']:
                query += " AND fornecedor LIKE ?"
                params.append(f"%{filters['fornecedor']}%")
            if 'status' in filters and filters['status']:
                query += " AND status = ?"
                params.append(filters['status'])
                
        try:
            self.cursor.execute(query, params)
            results = self.cursor.fetchall()
            return results
        except sqlite3.Error as e:
            print(f"Erro na consulta: {e}")
            return []
        finally:
            self.disconnect()

    def delete_nfe(self, chave_acesso):
        """
        Exclui uma nota fiscal usando sua chave de acesso.
        """
        try:
            self.connect()
            sql_delete = "DELETE FROM notas_fiscais WHERE chave_acesso = ?;"
            self.cursor.execute(sql_delete, (chave_acesso,))
            self.conn.commit()
            print(f"Nota fiscal com a chave '{chave_acesso}' excluída com sucesso.")
            return True
        except sqlite3.Error as e:
            print(f"Erro ao excluir a nota fiscal: {e}")
            return False
        finally:
            self.disconnect()

# Exemplo de uso da classe:
if __name__ == '__main__':
    db = DatabaseManager()

    # 1. Cria a tabela (se ela não existir)
    db.create_table()

    # 2. Insere algumas notas fiscais de exemplo
    db.insert_nfe('1111222233334444555566667777888899990000', '2025-09-15', 950.00, 'Sementes Top Ltda.', 'Pendente', '111.222.333-44')
    db.insert_nfe('9876543210987654321098765432109876543210', '2025-09-18', 5150.00, 'Fertilândia S/A', 'Emitida', '111.222.333-44')
    db.insert_nfe('1234567890123456789012345678901234567890', '2025-09-20', 2500.00, 'Agro Futuro Ltda.', 'Emitida', '111.222.333-44')

    # 3. Consulta as notas fiscais
    print("\n--- Consultando todas as notas fiscais ---")
    notas = db.get_nfe()
    for nota in notas:
        print(nota)

    # 4. Consulta notas de um fornecedor específico
    print("\n--- Consultando notas da 'Fertilândia' ---")
    filtros = {'fornecedor': 'Fertilândia'}
    notas_filtradas = db.get_nfe(filters=filtros)
    for nota in notas_filtradas:
        print(nota)
        
    # 5. Consulta notas dentro de um período
    print("\n--- Consultando notas de 15/09/2025 a 19/09/2025 ---")
    filtros = {'data_inicio': '2025-09-15', 'data_fim': '2025-09-19'}
    notas_filtradas = db.get_nfe(filters=filtros)
    for nota in notas_filtradas:
        print(nota)

    # 6. Exclui uma nota fiscal
    print("\n--- Excluindo uma nota fiscal ---")
    db.delete_nfe('1111222233334444555566667777888899990000')

    # 7. Consulta novamente para confirmar a exclusão
    print("\n--- Verificando a exclusão ---")
    notas = db.get_nfe()
    for nota in notas:
        print(nota)