import requests
from bs4 import BeautifulSoup
import re
import os

class NFeExtractor:
    """
    Uma classe para extrair dados de notas fiscais eletrônicas (NF-e) a partir de links.

    A classe gerencia as requisições HTTP, a análise do HTML com BeautifulSoup e a
    extração estruturada dos dados da nota.
    """
    def __init__(self, config):
        """
        Inicializa a classe NFeExtractor com um dicionário de configurações.

        Args:
            config (dict): Dicionário contendo todos os seletores e configurações.
        """
        self.config = config

    def _get_html_content(self, link):
        """
        Faz a requisição HTTP para obter o conteúdo HTML da nota fiscal e salva-o em um arquivo.

        Args:
            link (str): O link completo para a nota fiscal.

        Returns:
            tuple: Uma tupla contendo o conteúdo HTML (str) e a chave de acesso (str) extraída do link,
                   ou (None, None) em caso de erro.
        """
        try:
            response = requests.get(link, timeout=self.config['geral']['timeout_requisicao'])
            response.raise_for_status()
            
            chave_acesso_url = link.split('p=')[1].split('|')[0]
            
            # Salva o HTML para verificação futura
            html_nome = f"{self.config['geral']['nome_inicial_html']}{chave_acesso_url}.html"
            html_path = os.path.join(self.config['geral']['pasta_dados'], html_nome)
            with open(html_path, "w", encoding="utf-8") as f:
                f.write(response.text)
            
            return response.text, chave_acesso_url
        except requests.exceptions.RequestException as e:
            return None, None
        except IndexError:
            return None, None
            
    def _extract_data_from_soup(self, soup):
        """
        Extrai todos os dados de uma nota fiscal a partir de um objeto BeautifulSoup.
        
        Args:
            soup (BeautifulSoup): O objeto BeautifulSoup do HTML da nota.

        Returns:
            dict: Um dicionário com todos os dados extraídos.
        """
        data = {}

        # Chave de Acesso
        chave_tag = soup.find('span', class_=self.config['geral']['chave_acesso_class'])
        data['Chave de Acesso'] = re.sub(r'\s+', '', chave_tag.text.strip()) if chave_tag else "N/A"

        # Dados do Emitente
        div_emitente = soup.find('div', class_=self.config['emitente']['div_principal_class'])
        if div_emitente:
            data['Nome Emitente'] = div_emitente.find('div', id=self.config['emitente']['nome_emitente_id']).text.strip() if div_emitente.find('div', id=self.config['emitente']['nome_emitente_id']) else "N/A"
            cnpj_tag = div_emitente.find('div', class_=self.config['emitente']['cnpj_endereco_class'])
            data['CNPJ Emitente'] = cnpj_tag.text.replace("CNPJ:", "").strip() if cnpj_tag and "CNPJ:" in cnpj_tag.text else "N/A"
            endereco_tags = div_emitente.find_all('div', class_=self.config['emitente']['cnpj_endereco_class'])
            data['Endereco Emitente'] = re.sub(r'\s+', ' ', endereco_tags[1].text.strip().replace('\n', ' ').replace(' ,', ',').strip()) if len(endereco_tags) > 1 else "N/A"

        # Valores Totais
        total_nota_div = soup.find('div', id=self.config['totais']['div_principal_id'])
        if total_nota_div:
            for linha in total_nota_div.find_all('div', id=self.config['totais']['linha_total_id']):
                label_tag = linha.find('label')
                span_total_numb = linha.find('span', class_=self.config['totais']['valor_numb_class'])
                if label_tag and span_total_numb:
                    label_text = label_tag.text.strip()
                    value_text = span_total_numb.text.strip()
                    if "Valor total R$:" in label_text:
                        data['Valor Total Nota (Produtos/Serviços)'] = value_text
                    elif "Descontos R$:" in label_text:
                        data['Descontos'] = value_text
                    elif "Valor a pagar R$:" in label_text:
                        data['Valor a Pagar'] = value_text

        # Itens da Nota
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

        # Dados do Consumidor
        collapsible_consumidor_div = None
        all_collapsible_divs = soup.find_all('div', {'data-role': self.config['consumidor']['collapsible_div_data_role']})
        for div in all_collapsible_divs:
            h4_tag = div.find('h4')
            if h4_tag and self.config['consumidor']['collapsible_h4_text'] in h4_tag.text:
                collapsible_consumidor_div = div
                break
        
        data['CPF Consumidor'] = "N/A"
        data['Nome Consumidor'] = "N/A"
        data['Endereco Consumidor'] = "N/A"
        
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
        
        return data

    def processar_link(self, link):
        """
        Processa um único link de nota fiscal, extraindo seus dados.
        
        Args:
            link (str): O link completo para a nota fiscal.
        
        Returns:
            dict: Um dicionário com os dados da nota ou None em caso de falha.
        """
        html_content, chave_acesso = self._get_html_content(link)
        if not html_content:
            return None
            
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
            dados_nota = self._extract_data_from_soup(soup)
            dados_nota['Link Original'] = link
            return dados_nota
        except Exception as e:
            return None
