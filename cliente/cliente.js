let horarioSelecionado = null;
let dadosRecuperacao = null;

function hojeISO() {
    const agora = new Date();
    const ano = agora.getFullYear();
    const mes = String(agora.getMonth() + 1).padStart(2, '0');
    const dia = String(agora.getDate()).padStart(2, '0');
    return `${ano}-${mes}-${dia}`;
}

function isoParaBR(valor) {
    const partes = valor.match(/^([0-9]{4})-([0-9]{2})-([0-9]{2})$/);
    return partes ? `${partes[3]}/${partes[2]}/${partes[1]}` : '';
}

function sincronizarData(idData, idDisplay) {
    const data = document.getElementById(idData);
    const display = document.getElementById(idDisplay);
    display.value = isoParaBR(data.value);
}

function abrirSeletorData(idData) {
    const data = document.getElementById(idData);
    if (typeof data.showPicker === 'function') {
        data.showPicker();
    } else {
        data.click();
    }
}

document.getElementById('inputData').value = hojeISO();
sincronizarData('inputData', 'inputDataDisplay');

function mudarAba(idAba, btn) {
    document.querySelectorAll('.tab-content').forEach(el => el.classList.remove('active'));
    document.querySelectorAll('.tab-btn').forEach(el => el.classList.remove('active'));
    document.getElementById(idAba).classList.add('active');
    btn.classList.add('active');

    if (idAba === 'aba-agendados') {
        carregarAgendados();
    } else {
        buscarHorarios();
    }
}

function fecharModal(id) {
    document.getElementById(id).classList.remove('open');
}

const cacheProtocolo = new Map();

async function enviarComando(comando) {
    try {
        const partes = comando.split('|');
        const acao = partes[0];
        let url;
        let options = { headers: { 'Accept': 'application/json' } };

        if (acao === 'LIST_SPECIALTIES') {
            url = '/api/specialties';
        } else if (acao === 'LIST_DOCTORS') {
            url = `/api/doctors?specialty=${encodeURIComponent(partes[1] || '')}`;
        } else if (acao === 'LIST_SLOTS') {
            url = `/api/slots?doctor=${encodeURIComponent(partes[1])}&date=${encodeURIComponent(partes[2])}`;
        } else if (acao === 'BOOK') {
            url = '/api/bookings';
            options = { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ doctorId: partes[1], date: partes[2], time: partes[3], patient: partes[4], birthDate: partes[5] }) };
        } else if (acao === 'LIST_BOOKINGS') {
            url = '/api/bookings';
        } else if (acao === 'CANCEL') {
            url = `/api/bookings/${encodeURIComponent(partes[1])}`;
            options = { method: 'DELETE', headers: { 'Accept': 'application/json' } };
        } else if (acao === 'RESCHEDULE') {
            url = `/api/bookings/${encodeURIComponent(partes[1])}`;
            options = { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ doctorId: partes[2], date: partes[3], time: partes[4] }) };
        } else if (acao === 'RESET_PIN') {
            url = '/api/bookings/reset-pin';
            options = { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ patient: partes[1], birthDate: partes[2], date: partes[3], time: partes[4] }) };
        } else {
            return null;
        }

        const usaCache = acao === 'LIST_SPECIALTIES' || acao === 'LIST_DOCTORS';
        const entradaCache = usaCache ? cacheProtocolo.get(url) : null;

        if (entradaCache?.etag) {
            options.headers = {
                ...options.headers,
                'If-None-Match': entradaCache.etag
            };
        }

        const response = await fetch(url, options);

        if (response.status === 304 && entradaCache) {
            console.log(`[CACHE 304] ${url}`);
            return entradaCache.resposta;
        }

        const data = await response.json();
        const resposta = data.resposta || null;
        const etag = response.headers.get('ETag');

        if (usaCache && resposta && resposta.startsWith('200|') && etag) {
            cacheProtocolo.set(url, { etag, resposta });
        }

        return resposta;
    } catch (err) {
        alert('Falha de comunicação com o servidor.');
        return null;
    }
}

async function carregarEspecialidades() {
    const resp = await enviarComando('LIST_SPECIALTIES');
    if (resp && resp.startsWith('200|')) {
        const select = document.getElementById('selectEspecialidade');
        select.innerHTML = '';
        resp.split('|')[1].split(';').forEach(esp => {
            const opt = document.createElement('option');
            opt.value = esp;
            opt.textContent = esp;
            select.appendChild(opt);
        });
        carregarMedicos();
    }
}

async function carregarMedicos() {
    const esp = document.getElementById('selectEspecialidade').value;
    const resp = await enviarComando(`LIST_DOCTORS|${esp}`);
    if (resp && resp.startsWith('200|')) {
        const select = document.getElementById('selectMedico');
        select.innerHTML = '';
        resp.split('|')[1].split(';').forEach(item => {
            const [id, nome] = item.split(':');
            const opt = document.createElement('option');
            opt.value = id;
            opt.textContent = nome;
            select.appendChild(opt);
        });
        buscarHorarios();
    }
}

async function buscarHorarios() {
    const medId = document.getElementById('selectMedico').value;
    const data = document.getElementById('inputData').value;
    if (!medId || !data) return;

    horarioSelecionado = null;
    const resp = await enviarComando(`LIST_SLOTS|${medId}|${data}`);
    if (resp && resp.startsWith('200|')) {
        const grid = document.getElementById('gridHorarios');
        grid.innerHTML = '';
        resp.split('|')[1].split(';').forEach(slot => {
            const [hora, status] = slot.split('=');
            const btn = document.createElement('button');
            btn.type = 'button';
            const isLivre = status === 'LIVRE';
            btn.className = `slot-btn ${isLivre ? 'free' : 'busy'}`;
            btn.textContent = hora;
            btn.disabled = !isLivre;

            if (isLivre) {
                btn.onclick = () => {
                    document.querySelectorAll('.slot-btn').forEach(b => b.classList.remove('selected'));
                    btn.classList.add('selected');
                    horarioSelecionado = hora;
                };
            }
            grid.appendChild(btn);
        });
    }
}

async function confirmarAgendamento() {
    const nome = document.getElementById('inputNome').value.trim();
    const nasc = document.getElementById('inputNascimento').value;
    const medId = document.getElementById('selectMedico').value;
    const data = document.getElementById('inputData').value;

    if (!nome || !nasc) {
        alert('Passo 1: Preencha o nome e a data de nascimento do paciente.');
        return;
    }
    if (!data || !horarioSelecionado) {
        alert('Passo 3: Selecione um dia e um horário disponível.');
        return;
    }

    const resp = await enviarComando(`BOOK|${medId}|${data}|${horarioSelecionado}|${nome}|${nasc}`);
    if (resp) {
        const partes = resp.split('|');
        if (partes[0] === '200') {
            document.getElementById('tituloModalSenha').textContent = '✅ Consulta Confirmada!';
            document.getElementById('textoSenhaGerada').textContent = partes[2];
            document.getElementById('modalSenha').classList.add('open');

            document.getElementById('inputNome').value = '';
            document.getElementById('inputNascimento').value = '';
            document.getElementById('inputNascimentoDisplay').value = '';
            buscarHorarios();
        } else {
            alert(`Erro: ${partes[2]}`);
            buscarHorarios();
        }
    }
}

async function carregarAgendados() {
    const resp = await enviarComando('LIST_BOOKINGS');
    const tbody = document.getElementById('tabelaAgendados');
    tbody.innerHTML = '';

    if (resp && resp.startsWith('200|')) {
        const payload = resp.split('|')[1];
        if (payload === 'EMPTY') {
            tbody.innerHTML = '<tr><td colspan="5" style="text-align:center; color: var(--text-muted);">Nenhuma consulta agendada no momento.</td></tr>';
            return;
        }

        payload.split('#').forEach(linha => {
            const [paciente, nasc, esp, medico, data, hora] = linha.split(';');
            const tr = document.createElement('tr');
            tr.innerHTML = `
                    <td><strong>${paciente}</strong></td>
                    <td>${nasc}</td>
                    <td>${esp}<br><small style="color:var(--text-muted)">${medico}</small></td>
                    <td><strong>${data}</strong> às <strong>${hora}</strong></td>
                    <td>
                        <div class="action-btns">
                            <button class="btn-sm btn-reschedule" onclick="abrirModalRemarcar('${paciente}', '${esp}')">Remarcar</button>
                            <button class="btn-sm btn-cancel" onclick="cancelarComSenha('${paciente}')">Cancelar</button>
                            <button class="btn-sm btn-recover" onclick="abrirModalRecuperar('${paciente}', '${data}', '${hora}')">Esqueci a senha</button>
                        </div>
                    </td>
                `;
            tbody.appendChild(tr);
        });
    }
}

async function cancelarComSenha(paciente) {
    const senha = prompt(`Para CANCELAR a consulta de ${paciente}, digite a senha de 4 dígitos:`);
    if (!senha) return;

    const resp = await enviarComando(`CANCEL|${senha}`);
    if (resp) {
        const partes = resp.split('|');
        alert(partes[2]);
        if (partes[0] === '200') {
            carregarAgendados();
        }
    }
}

async function abrirModalRemarcar(paciente, especialidade) {
    document.getElementById('infoRemarcar').textContent = `Paciente: ${paciente} (${especialidade})`;
    document.getElementById('remarcarSenha').value = '';
    document.getElementById('remarcarData').value = hojeISO();
    sincronizarData('remarcarData', 'remarcarDataDisplay');

    const resp = await enviarComando(`LIST_DOCTORS|${especialidade}`);
    if (resp && resp.startsWith('200|')) {
        const select = document.getElementById('remarcarMedico');
        select.innerHTML = '';
        resp.split('|')[1].split(';').forEach(item => {
            const [id, nome] = item.split(':');
            const opt = document.createElement('option');
            opt.value = id;
            opt.textContent = nome;
            select.appendChild(opt);
        });
        await carregarHorariosRemarcar();
        document.getElementById('modalRemarcar').classList.add('open');
    }
}

async function carregarHorariosRemarcar() {
    const medId = document.getElementById('remarcarMedico').value;
    const data = document.getElementById('remarcarData').value;
    const selectHora = document.getElementById('remarcarHora');
    selectHora.innerHTML = '';

    const resp = await enviarComando(`LIST_SLOTS|${medId}|${data}`);
    if (resp && resp.startsWith('200|')) {
        resp.split('|')[1].split(';').forEach(slot => {
            const [hora, status] = slot.split('=');
            if (status === 'LIVRE') {
                const opt = document.createElement('option');
                opt.value = hora;
                opt.textContent = hora;
                selectHora.appendChild(opt);
            }
        });
    }
}

async function executarRemarcacao() {
    const senha = document.getElementById('remarcarSenha').value.trim();
    const novoMed = document.getElementById('remarcarMedico').value;
    const novaData = document.getElementById('remarcarData').value;
    const novaHora = document.getElementById('remarcarHora').value;

    if (senha.length !== 4) {
        alert('Informe a senha de 4 dígitos.');
        return;
    }
    if (!novaHora) {
        alert('Não há horários livres nesta data.');
        return;
    }

    const resp = await enviarComando(`RESCHEDULE|${senha}|${novoMed}|${novaData}|${novaHora}`);
    if (resp) {
        const partes = resp.split('|');
        alert(partes[2]);
        if (partes[0] === '200') {
            fecharModal('modalRemarcar');
            carregarAgendados();
        }
    }
}

// RECUPERAÇÃO / REDEFINIÇÃO DE SENHA
function abrirModalRecuperar(paciente, data, hora) {
    dadosRecuperacao = { paciente, data, hora };
    document.getElementById('infoRecuperar').textContent = `Consulta de ${paciente} no dia ${data} às ${hora}`;
    document.getElementById('recuperarNascimento').value = '';
    document.getElementById('recuperarNascimentoDisplay').value = '';
    document.getElementById('modalRecuperar').classList.add('open');
}

async function executarRecuperacao() {
    const nasc = document.getElementById('recuperarNascimento').value;
    if (!nasc) {
        alert('Selecione a data de nascimento para validar sua identidade.');
        return;
    }

    const { paciente, data, hora } = dadosRecuperacao;
    const resp = await enviarComando(`RESET_PIN|${paciente}|${nasc}|${data}|${hora}`);
    if (resp) {
        const partes = resp.split('|');
        if (partes[0] === '200') {
            fecharModal('modalRecuperar');
            document.getElementById('tituloModalSenha').textContent = '🔑 Nova Senha Gerada!';
            document.getElementById('textoSenhaGerada').textContent = partes[2];
            document.getElementById('modalSenha').classList.add('open');
        } else {
            alert(`Erro: ${partes[2]}`);
        }
    }
}

window.onload = carregarEspecialidades;
