const qrcodeLinkInput = document.getElementById('qrcodeLink');
const statusMessage = document.getElementById('statusMessage');
const btnScan = document.getElementById('btnScan');
const btnImportFile = document.getElementById('btnImportFile');
const fileLinkInput = document.getElementById('fileLinkInput');
const btnPaste = document.getElementById('btnPaste');
const btnSubmitSingle = document.getElementById('btnSubmitSingle');
const nfeForm = document.getElementById('nfeForm'); 
const reviewArea = document.getElementById('reviewArea');
const mainContainer = document.getElementById('mainContainer'); 

let linksToProcess = []; 

function updateStatus(message, className, autoClear=false) {
    statusMessage.className = className;
    statusMessage.innerHTML = message;
    statusMessage.style.display = 'block';
    if (autoClear) {
            setTimeout(() => {
            statusMessage.style.display = 'none';
            statusMessage.innerHTML = '';
        }, 5000); 
    }
}

function toggleFormState(disable) {
    qrcodeLinkInput.disabled = disable;
    btnScan.disabled = disable;
    btnImportFile.disabled = disable;
    btnPaste.disabled = disable;
    btnSubmitSingle.disabled = disable;
    
    mainContainer.setAttribute('aria-busy', disable ? 'true' : 'false');
}

async function processLink(link) {
        const trimmedLink = link.trim();
    if (!trimmedLink || !trimmedLink.startsWith('http')) {
        return { status: 'error', message: `Link inválido/vazio: "${trimmedLink}"` };
    }

    try {
        // Endpoint mantido: /processar_salvar
        const response = await fetch('/processar_salvar', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded',
            },
            body: new URLSearchParams({
                'qrcodeLink': trimmedLink,
            })
        });
        return await response.json();
    } catch (error) {
        console.error(`Erro de rede ao processar o link: ${trimmedLink}`, error);
        return { status: 'error', message: `Erro de rede/timeout.` };
    }
}

btnScan.addEventListener('click', function() {
    updateStatus('Funcionalidade de scanner de câmera não disponível para navegadores desktop. Por favor, cole o link manualmente ou use o botão Colar.', 'warning', true);
    reviewArea.innerHTML = ''; 
});

btnImportFile.addEventListener('click', function() {
    fileLinkInput.click();
    reviewArea.innerHTML = ''; 
});

fileLinkInput.addEventListener('change', async function(event) {
    const file = event.target.files[0];
    event.target.value = ''; 

    if (!file) {
        updateStatus('Nenhum arquivo selecionado.', 'warning');
        return;
    }

    const formData = new FormData();
    formData.append('linkFile', file);

    toggleFormState(true); 
    updateStatus(`
        <i class="fas fa-spinner fa-spin"></i> 
        Enviando arquivo '${file.name}' e verificando links no servidor...
    `, 'info');
    
    reviewArea.innerHTML = ''; 
    
    try {
        // Endpoint mantido: /upload_links_file
        const response = await fetch('/upload_links_file', {
            method: 'POST',
            body: formData 
        });

        const data = await response.json();

        if (data.status === 'success') {
            linksToProcess = data.links_data; 
            
            const totalNewLinks = linksToProcess.filter(l => l.isNew).length;
            
            updateStatus(`Verificação concluída. ${totalNewLinks} novos links prontos para revisão.`, 'success');
            renderReviewTable(); 
        } else {
            updateStatus(data.message || 'Erro desconhecido ao processar o arquivo.', 'error');
        }
    } catch (error) {
        console.error('Erro de rede/servidor durante o upload:', error);
        updateStatus('Erro de rede ou falha no servidor ao processar o arquivo.', 'error');
    } finally {
        toggleFormState(false);
    }
});

btnPaste.addEventListener('click', async function() {
    reviewArea.innerHTML = ''; 
    if (!navigator.clipboard) {
        updateStatus('Seu navegador não suporta acesso direto à área de transferência.', 'error', true);
        return;
    }

    try {
        const text = await navigator.clipboard.readText();
        if (text) {
            const singleLink = text.trim().split('\n')[0]; 
            qrcodeLinkInput.value = singleLink;
            updateStatus('Link colado da área de transferência com sucesso!', 'success', true);
        } else {
            updateStatus('A área de transferência está vazia ou contém texto inválido.', 'warning', true);
        }
    } catch (err) {
        updateStatus('Permissão para acessar a área de transferência negada. Cole o link manualmente.', 'error', true);
    }
});

nfeForm.addEventListener('submit', async function(event) {
    event.preventDefault();

    reviewArea.innerHTML = ''; 

    const qrcodeLink = qrcodeLinkInput.value;

    if (!qrcodeLink.startsWith('http')) {
        updateStatus('Por favor, insira um link (URL) válido.', 'error');
        return;
    }
    
    toggleFormState(true);
    updateStatus('Processando link único... Por favor, aguarde.', 'warning');

    const data = await processLink(qrcodeLink);

    toggleFormState(false);

    statusMessage.innerHTML = ''; 
    statusMessage.style.display = 'block';

    if (data.status === 'success') {
        statusMessage.className = 'success';
        
        const successText = document.createTextNode('Nota fiscal processada e salva com sucesso! ');
        statusMessage.appendChild(successText);
        
        qrcodeLinkInput.value = '';

        if (data.redirect_url) {
            const viewButton = document.createElement('button');
            viewButton.textContent = 'Visualizar Detalhes';
            viewButton.style.cssText = `
                margin-left: 10px;
                border-radius: 50px;
                padding: 8px 15px;
                font-size: 0.9em;
                background-color: #0056b3; 
                color: white;
                border: none;
                cursor: pointer;
                transition: background-color 0.3s;
            `;
            viewButton.onmouseover = () => viewButton.style.backgroundColor = '#004080';
            viewButton.onmouseout = () => viewButton.style.backgroundColor = '#0056b3';
            
            viewButton.onclick = function() {
                window.location.href = data.redirect_url;
            };
            
            statusMessage.appendChild(viewButton);
        }
    } else {
        statusMessage.className = 'error';
        statusMessage.textContent = data.message || 'Erro ao processar o link da nota fiscal.';
    }
});

function renderReviewTable() {
    reviewArea.innerHTML = ''; 

    const newLinks = linksToProcess.filter(link => link.isNew && link.status !== 'failed');
    const failedLinks = linksToProcess.filter(link => link.status === 'failed');

    if (newLinks.length === 0 && failedLinks.length === 0) {
            reviewArea.innerHTML = `<p class="warning">Nenhum link novo ou pendente encontrado no arquivo. Todos já estão cadastrados.</p>`;
            return;
    }

    const container = document.createElement('div');
    container.className = 'review-table-container';
    
    let tableHTML = `
        <table class="review-table">
            <thead>
                <tr>
                    <th style="width: 50px; text-align: center;">
                        <input type="checkbox" id="masterCheckbox" checked>
                    </th>
                    <th>Link do QR Code (${newLinks.length} Novos/Pendentes)</th>
                </tr>
            </thead>
            <tbody>
    `;
    
    linksToProcess.forEach(link => {
        let linkClass = '';
        let checkboxHTML = '';
        let linkText = link.url;
        let statusIcon = '';

        if (link.status === 'failed') {
            linkClass = 'link-falhou';
            checkboxHTML = `<input type="checkbox" class="link-checkbox" data-link-id="${link.id}" checked>`;
            statusIcon = `<i class="fas fa-exclamation-circle link-status-icon" title="${link.statusText || 'Erro no processamento'}"></i>`;
            linkText = `${link.url} (Falhou: ${link.statusText || 'Erro desconhecido'})`;
        } else if (!link.isNew) {
            linkClass = 'link-cadastrado';
            checkboxHTML = `<span title="Link já cadastrado - não será processado.">--</span>`;
            linkText = `${link.url} (${link.statusText})`;
        } else { // Link novo (pendente de salvamento)
            checkboxHTML = `<input type="checkbox" class="link-checkbox" data-link-id="${link.id}" checked>`;
        }

        tableHTML += `
            <tr>
                <td style="text-align: center;">${checkboxHTML}</td>
                <td class="${linkClass}">${linkText}${statusIcon}</td>
            </tr>
        `;
    });

    tableHTML += `
            </tbody>
        </table>
        <button type="button" class="btn btn-confirm-selection" id="btnConfirmSelection">
            <i class="fas fa-save"></i> Confirmar Salvamento dos Selecionados
        </button>
        <div id="batchStatusMessage" style="margin-top: 10px;"></div>
    `;
    
    container.innerHTML = tableHTML;
    reviewArea.appendChild(container);

    document.getElementById('masterCheckbox').addEventListener('change', toggleAllCheckboxes);
    document.getElementById('btnConfirmSelection').addEventListener('click', confirmSelectedLinks);
}

function toggleAllCheckboxes(event) {
    const isChecked = event.target.checked;
    document.querySelectorAll('.link-checkbox').forEach(checkbox => {
        checkbox.checked = isChecked;
    });
}

async function confirmSelectedLinks() {
    const batchStatusMessage = document.getElementById('batchStatusMessage');
    const selectedCheckboxes = document.querySelectorAll('.link-checkbox:checked'); 
    
    if (selectedCheckboxes.length === 0) {
        batchStatusMessage.className = 'error';
        batchStatusMessage.textContent = 'Selecione pelo menos um link novo para salvar.';
        return;
    }

    toggleFormState(true);
    document.getElementById('btnConfirmSelection').disabled = true;

    const linksToSave = Array.from(selectedCheckboxes).map(checkbox => {
        const linkId = parseInt(checkbox.getAttribute('data-link-id'));
        return linksToProcess.find(link => link.id === linkId);
    });
    
    const totalToSave = linksToSave.length;
    let successfulLinks = 0;
    
    batchStatusMessage.className = 'warning';
    batchStatusMessage.textContent = `Iniciando salvamento em lote de ${totalToSave} links...`;
    
    for (let i = 0; i < totalToSave; i++) {
        const linkObj = linksToSave[i];
        batchStatusMessage.textContent = `Processando link ${i + 1} de ${totalToSave}...`;
        
        const result = await processLink(linkObj.url);

        if (result.status === 'success') {
            successfulLinks++;
            linkObj.isNew = false; 
            linkObj.statusText = 'Salvo com sucesso';
            linkObj.status = 'processed';
        } else {
            linkObj.status = 'failed'; 
            linkObj.statusText = result.message || 'Falha ao processar';
        }
    }
    
    toggleFormState(false);
    qrcodeLinkInput.value = ''; 

    if (successfulLinks === totalToSave) {
        updateStatus(`Sucesso! Todos os ${totalToSave} links selecionados foram processados e salvos.`, 'success');
        reviewArea.innerHTML = ''; 
    } else if (successfulLinks > 0) {
        const failedCount = totalToSave - successfulLinks;
        let message = `Concluído: ${successfulLinks} de ${totalToSave} links salvos com sucesso.`;
        message += ` **${failedCount} links falharam**. Revise a tabela abaixo e tente novamente.`;
        
        updateStatus(message, 'warning'); 
        
        renderReviewTable(); 
    } else {
        updateStatus(`Falha: Nenhum link selecionado foi salvo com sucesso.`, 'error');
        renderReviewTable(); 
    }
    batchStatusMessage.textContent = ''; 
}
