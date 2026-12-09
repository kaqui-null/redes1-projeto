from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import threading
import random
import json
import os
from datetime import datetime
from urllib.parse import urlparse, parse_qs

HOST = '127.0.0.1'
PORT = 8080

db_lock = threading.Lock()

medicos = {
    # 1. Cardiologia
    "MED01": {"nome": "Dra. Ana Silva", "especialidade": "Cardiologia"},
    "MED02": {"nome": "Dr. Roberto Mendes", "especialidade": "Cardiologia"},
    "MED03": {"nome": "Dra. Helena Castro", "especialidade": "Cardiologia"},
    "MED04": {"nome": "Dr. Marcelo Vieira", "especialidade": "Cardiologia"},

    # 2. Dermatologia
    "MED05": {"nome": "Dr. Carlos Souza", "especialidade": "Dermatologia"},
    "MED06": {"nome": "Dra. Juliana Costa", "especialidade": "Dermatologia"},
    "MED07": {"nome": "Dra. Fernanda Rocha", "especialidade": "Dermatologia"},
    "MED08": {"nome": "Dr. Thiago Almeida", "especialidade": "Dermatologia"},

    # 3. Pediatria
    "MED09": {"nome": "Dra. Beatriz Lima", "especialidade": "Pediatria"},
    "MED10": {"nome": "Dr. Gabriel Nunes", "especialidade": "Pediatria"},
    "MED11": {"nome": "Dra. Camila Ribeiro", "especialidade": "Pediatria"},
    "MED12": {"nome": "Dr. Rafael Moreira", "especialidade": "Pediatria"},

    # 4. Ortopedia
    "MED13": {"nome": "Dr. Lucas Martins", "especialidade": "Ortopedia"},
    "MED14": {"nome": "Dr. Rodrigo Barbosa", "especialidade": "Ortopedia"},
    "MED15": {"nome": "Dra. Patrícia Gomes", "especialidade": "Ortopedia"},
    "MED16": {"nome": "Dr. André Cardoso", "especialidade": "Ortopedia"},

    # 5. Neurologia
    "MED17": {"nome": "Dra. Mariana Azevedo", "especialidade": "Neurologia"},
    "MED18": {"nome": "Dr. Eduardo Freitas", "especialidade": "Neurologia"},
    "MED19": {"nome": "Dra. Vanessa Monteiro", "especialidade": "Neurologia"},
    "MED20": {"nome": "Dr. Bruno Teixeira", "especialidade": "Neurologia"},

    # 6. Oftalmologia
    "MED21": {"nome": "Dr. Felipe Correia", "especialidade": "Oftalmologia"},
    "MED22": {"nome": "Dra. Larissa Duarte", "especialidade": "Oftalmologia"},
    "MED23": {"nome": "Dr. Gustavo Pinto", "especialidade": "Oftalmologia"},
    "MED24": {"nome": "Dra. Renata Nogueira", "especialidade": "Oftalmologia"}
}

horarios_padrao = ["08:00", "09:00", "10:00", "11:00", "14:00", "15:00", "16:00"]
agenda = {}        # (id_medico, data) -> {hora: None ou dict}
agendamentos = {}  # senha_4_digitos -> dict completo do agendamento

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
JSON_PATHS = (
    os.path.join(BASE_DIR, "data", "agendamentos.json"),
    os.path.join(BASE_DIR, "agendamentos.json"),
)

def gerar_etag(texto: str) -> str:
    return f'"{hashlib.md5(texto.encode("utf-8")).hexdigest()[:12]}"'

def normalizar_data(valor):
    valor = str(valor or "").strip()
    for formato, saida in (("%d/%m/%Y", "%d/%m/%Y"), ("%Y-%m-%d", "%d/%m/%Y")):
        try:
            return datetime.strptime(valor, formato).strftime(saida)
        except ValueError:
            pass
    return valor

def salvar_agendamentos():
    registros = list(agendamentos.values())
    for caminho in JSON_PATHS:
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        temporario = caminho + ".tmp"
        with open(temporario, "w", encoding="utf-8") as f:
            json.dump(registros, f, ensure_ascii=False, indent=2)
        os.replace(temporario, caminho)

def carregar_agendamentos():
    for caminho in JSON_PATHS:
        if not os.path.isfile(caminho):
            continue
        try:
            with open(caminho, "r", encoding="utf-8") as f:
                registros = json.load(f)
        except (json.JSONDecodeError, OSError):
            continue

        if not isinstance(registros, list):
            continue

        for registro in registros:
            if not isinstance(registro, dict):
                continue

            if "nascimento" in registro:
                registro["nascimento"] = normalizar_data(registro["nascimento"])
            if "data" in registro:
                registro["data"] = normalizar_data(registro["data"])

            senha = str(registro.get("senha") or registro.get("pin") or "")
            id_medico = registro.get("id_medico")
            if not senha or not id_medico:
                continue

            agendamentos[senha] = registro
            inicializar_data(id_medico, registro["data"])
            agenda[(id_medico, registro["data"])][registro["hora"]] = registro

        if agendamentos:
            break

    if agendamentos:
        salvar_agendamentos()

def inicializar_data(id_medico, data):
    if (id_medico, data) not in agenda:
        agenda[(id_medico, data)] = {h: None for h in horarios_padrao}

def gerar_senha_unica():
    while True:
        senha = f"{random.randint(1000, 9999)}"
        if senha not in agendamentos:
            return senha

carregar_agendamentos()

def processar_comando(mensagem):
    partes = mensagem.strip().split("|")
    comando = partes[0].upper()

    with db_lock:
        if comando == "LIST_SPECIALTIES":
            especs = sorted(list({m["especialidade"] for m in medicos.values()}))
            return "200|" + ";".join(especs)

        elif comando == "LIST_DOCTORS":
            filtro_esp = partes[1] if len(partes) > 1 else ""
            lista = []
            for k, v in medicos.items():
                if not filtro_esp or v["especialidade"].lower() == filtro_esp.lower():
                    lista.append(f"{k}:{v['nome']}")
            return "200|" + ";".join(lista)

        elif comando == "LIST_SLOTS":
            if len(partes) != 3:
                return "400|BAD_REQUEST|Uso: LIST_SLOTS|id_medico|data"
            id_med, data = partes[1], normalizar_data(partes[2])
            if id_med not in medicos:
                return "404|NOT_FOUND|Medico nao encontrado"
            
            inicializar_data(id_med, data)
            slots = agenda[(id_med, data)]
            res = []
            for hora, info in slots.items():
                status = "LIVRE" if info is None else "OCUPADO"
                res.append(f"{hora}={status}")
            return "200|" + ";".join(res)

        elif comando == "BOOK":
            if len(partes) != 6:
                return "400|BAD_REQUEST|Uso: BOOK|id_medico|data|hora|paciente|nascimento"
            id_med, data, hora, paciente, nascimento = partes[1], normalizar_data(partes[2]), partes[3], partes[4], normalizar_data(partes[5])
            
            if id_med not in medicos:
                return "404|NOT_FOUND|Medico nao encontrado"
            
            inicializar_data(id_med, data)
            slots = agenda[(id_med, data)]
            
            if hora not in slots:
                return "404|NOT_FOUND|Horario invalido"
            
            if slots[hora] is not None:
                return "409|CONFLICT|Este horario acabou de ser ocupado por outro paciente!"
            
            senha = gerar_senha_unica()
            registro = {
                "senha": senha,
                "paciente": paciente,
                "nascimento": nascimento,
                "id_medico": id_med,
                "medico_nome": medicos[id_med]["nome"],
                "especialidade": medicos[id_med]["especialidade"],
                "data": data,
                "hora": hora
            }
            slots[hora] = registro
            agendamentos[senha] = registro
            salvar_agendamentos()
            return f"200|CONFIRMED|{senha}"

        elif comando == "LIST_BOOKINGS":
            if not agendamentos:
                return "200|EMPTY"
            itens = []
            for reg in agendamentos.values():
                itens.append(
                    f"{reg['paciente']};{reg['nascimento']};{reg['especialidade']};{reg['medico_nome']};{reg['data']};{reg['hora']}"
                )
            return "200|" + "#".join(itens)

        elif comando == "CANCEL":
            if len(partes) != 2:
                return "400|BAD_REQUEST|Uso: CANCEL|senha"
            senha = partes[1].strip()
            
            if senha not in agendamentos:
                return "401|INVALID_PIN|Senha de 4 digitos incorreta ou consulta nao encontrada."
            
            reg = agendamentos.pop(senha)
            agenda[(reg["id_medico"], reg["data"])][reg["hora"]] = None
            salvar_agendamentos()
            return f"200|CANCELED|Consulta de {reg['paciente']} ({reg['data']} as {reg['hora']}) cancelada!"

        elif comando == "RESCHEDULE":
            if len(partes) != 5:
                return "400|BAD_REQUEST|Uso: RESCHEDULE|senha|novo_id_med|nova_data|nova_hora"
            senha, novo_med, nova_data, nova_hora = partes[1].strip(), partes[2], normalizar_data(partes[3]), partes[4]

            if senha not in agendamentos:
                return "401|INVALID_PIN|Senha de 4 digitos incorreta."
            if novo_med not in medicos:
                return "404|NOT_FOUND|Medico nao encontrado."

            inicializar_data(novo_med, nova_data)
            novos_slots = agenda[(novo_med, nova_data)]

            if nova_hora not in novos_slots:
                return "404|NOT_FOUND|Horario invalido."
            if novos_slots[nova_hora] is not None:
                return "409|CONFLICT|O novo horario escolhido ja esta ocupado!"

            reg = agendamentos[senha]
            agenda[(reg["id_medico"], reg["data"])][reg["hora"]] = None

            reg["id_medico"] = novo_med
            reg["medico_nome"] = medicos[novo_med]["nome"]
            reg["especialidade"] = medicos[novo_med]["especialidade"]
            reg["data"] = nova_data
            reg["hora"] = nova_hora
            novos_slots[nova_hora] = reg
            salvar_agendamentos()

            return f"200|RESCHEDULED|Consulta remarcada para {nova_data} as {nova_hora} com {reg['medico_nome']}!"

        elif comando == "RESET_PIN":
            if len(partes) != 5:
                return "400|BAD_REQUEST|Uso: RESET_PIN|nome|nascimento|data|hora"
            nome_inf = partes[1].strip().lower()
            nasc_inf = normalizar_data(partes[2])
            data_inf = normalizar_data(partes[3])
            hora_inf = partes[4].strip()

            senha_antiga = None
            registro_encontrado = None
            for senha_atual, reg in agendamentos.items():
                if (reg["paciente"].strip().lower() == nome_inf and
                    reg["nascimento"] == nasc_inf and
                    reg["data"] == data_inf and
                    reg["hora"] == hora_inf):
                    senha_antiga = senha_atual
                    registro_encontrado = reg
                    break

            if not registro_encontrado:
                return "403|FORBIDDEN|Data de nascimento nao confere com o cadastro desta consulta."

            nova_senha = gerar_senha_unica()
            del agendamentos[senha_antiga]
            registro_encontrado["senha"] = nova_senha
            agendamentos[nova_senha] = registro_encontrado
            salvar_agendamentos()

            return f"200|PIN_RESET|{nova_senha}"

        else:
            return "400|UNKNOWN_COMMAND|Comando nao reconhecido pelo protocolo"

class AgendamentoHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def send_json(self, resposta, status=None):
        if status is None:
            try:
                status = int(resposta.split('|', 1)[0])
            except (ValueError, IndexError):
                status = 500
        payload = json.dumps({"resposta": resposta}).encode('utf-8')
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def send_cached_json(self, resposta):
        etag = gerar_etag(resposta) if isinstance(resposta, str) and resposta.startswith("200|") else None
        if_none_match = self.headers.get("If-None-Match", "").strip()

        if etag and if_none_match == etag:
            self.send_response(304)
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            return

        try:
            status = int(resposta.split("|", 1)[0])
        except (ValueError, IndexError):
            status = 500

        payload = json.dumps({"resposta": resposta}).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        if etag:
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(payload)

    def read_json(self):
        length = int(self.headers.get('Content-Length', 0))
        if not length:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode('utf-8'))
        except json.JSONDecodeError:
            return {}

    def send_file(self, caminho, content_type):
        if not os.path.isfile(caminho):
            self.send_error(404)
            return
        with open(caminho, "rb") as f:
            conteudo = f.read()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(conteudo)))
        self.end_headers()
        self.wfile.write(conteudo)

    def do_GET(self):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        parsed = urlparse(self.path)
        path = parsed.path

        if path in ("/", "/index.html", "/cliente", "/cliente/index.html"):
            self.send_file(os.path.join(base_dir, "cliente", "index.html"), "text/html; charset=utf-8")
        elif path == "/cliente/cliente.js":
            self.send_file(os.path.join(base_dir, "cliente", "cliente.js"), "application/javascript; charset=utf-8")
        elif path == "/css/style.css":
            self.send_file(os.path.join(base_dir, "css", "style.css"), "text/css; charset=utf-8")
        elif path == "/api/specialties":
            self.send_cached_json(processar_comando("LIST_SPECIALTIES"))
        elif path == "/api/doctors":
            specialty = parse_qs(parsed.query).get("specialty", [""])[0]
            self.send_cached_json(processar_comando(f"LIST_DOCTORS|{specialty}"))
        elif path == "/api/slots":
            query = parse_qs(parsed.query)
            doctor = query.get("doctor", [""])[0]
            date = query.get("date", [""])[0]
            self.send_json(processar_comando(f"LIST_SLOTS|{doctor}|{date}"))
        elif path == "/api/bookings":
            self.send_json(processar_comando("LIST_BOOKINGS"))
        else:
            self.send_error(404)

    def do_POST(self):
        parsed = urlparse(self.path)
        dados = self.read_json()

        if parsed.path == "/api/bookings":
            comando = f"BOOK|{dados.get('doctorId','')}|{dados.get('date','')}|{dados.get('time','')}|{dados.get('patient','')}|{dados.get('birthDate','')}"
        elif parsed.path == "/api/bookings/cancel":
            comando = f"CANCEL|{dados.get('pin','')}"
        elif parsed.path == "/api/bookings/reset-pin":
            comando = f"RESET_PIN|{dados.get('patient','')}|{dados.get('birthDate','')}|{dados.get('date','')}|{dados.get('time','')}"
        else:
            self.send_error(404)
            return

        resposta = processar_comando(comando)
        print(f"[{self.client_address[0]}] REQ >> {comando}")
        print(f"[{self.client_address[0]}] RES << {resposta}\n")
        self.send_json(resposta)

    def do_DELETE(self):
        parsed = urlparse(self.path)
        prefix = "/api/bookings/"
        if not parsed.path.startswith(prefix):
            self.send_error(404)
            return

        pin = parsed.path[len(prefix):]
        resposta = processar_comando(f"CANCEL|{pin}")
        print(f"[{self.client_address[0]}] REQ >> DELETE {parsed.path}")
        print(f"[{self.client_address[0]}] RES << {resposta}\n")
        self.send_json(resposta)

    def do_PUT(self):
        parsed = urlparse(self.path)
        prefix = "/api/bookings/"
        if not parsed.path.startswith(prefix):
            self.send_error(404)
            return

        pin = parsed.path[len(prefix):]
        dados = self.read_json()
        comando = f"RESCHEDULE|{pin}|{dados.get('doctorId','')}|{dados.get('date','')}|{dados.get('time','')}"
        resposta = processar_comando(comando)
        print(f"[{self.client_address[0]}] REQ >> {comando}")
        print(f"[{self.client_address[0]}] RES << {resposta}\n")
        self.send_json(resposta)

if __name__ == "__main__":
    server = ThreadingHTTPServer((HOST, PORT), AgendamentoHandler)
    print(f"=== SERVIDOR DE AGENDAMENTO RODANDO EM http://{HOST}:{PORT} ===")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor encerrado.")
        server.server_close()