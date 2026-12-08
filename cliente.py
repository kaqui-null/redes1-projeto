from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
import random
import json
import os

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

def inicializar_data(id_medico, data):
    if (id_medico, data) not in agenda:
        agenda[(id_medico, data)] = {h: None for h in horarios_padrao}

def gerar_senha_unica():
    while True:
        senha = f"{random.randint(1000, 9999)}"
        if senha not in agendamentos:
            return senha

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
            id_med, data = partes[1], partes[2]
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
            id_med, data, hora, paciente, nascimento = partes[1], partes[2], partes[3], partes[4], partes[5]
            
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
            return f"200|CANCELED|Consulta de {reg['paciente']} ({reg['data']} as {reg['hora']}) cancelada!"

        elif comando == "RESCHEDULE":
            if len(partes) != 5:
                return "400|BAD_REQUEST|Uso: RESCHEDULE|senha|novo_id_med|nova_data|nova_hora"
            senha, novo_med, nova_data, nova_hora = partes[1].strip(), partes[2], partes[3], partes[4]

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

            return f"200|RESCHEDULED|Consulta remarcada para {nova_data} as {nova_hora} com {reg['medico_nome']}!"

        elif comando == "RESET_PIN":
            if len(partes) != 5:
                return "400|BAD_REQUEST|Uso: RESET_PIN|nome|nascimento|data|hora"
            nome_inf = partes[1].strip().lower()
            nasc_inf = partes[2].strip()
            data_inf = partes[3].strip()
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

            return f"200|PIN_RESET|{nova_senha}"

        else:
            return "400|UNKNOWN_COMMAND|Comando nao reconhecido pelo protocolo"

class AgendamentoHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        base_dir = os.path.dirname(os.path.abspath(__file__))

        if self.path in ("/", "/index.html", "/pages/index.html"):
            caminho_html = os.path.join(base_dir, "pages", "index.html")
            if os.path.exists(caminho_html):
                self.send_response(200)
                self.send_header("Content-type", "text/html; charset=utf-8")
                self.end_headers()
                with open(caminho_html, "rb") as f:
                    self.wfile.write(f.read())
            else:
                self.send_error(404, "Arquivo pages/index.html nao encontrado.")

        elif self.path == "/css/style.css":
            caminho_css = os.path.join(base_dir, "css", "style.css")
            if os.path.exists(caminho_css):
                self.send_response(200)
                self.send_header("Content-type", "text/css; charset=utf-8")
                self.end_headers()
                with open(caminho_css, "rb") as f:
                    self.wfile.write(f.read())
            else:
                self.send_error(404, "Arquivo css/style.css nao encontrado.")
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == "/api/protocolo":
            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length).decode('utf-8')
            try:
                dados = json.loads(body)
                comando = dados.get("comando", "")
            except json.JSONDecodeError:
                comando = body

            print(f"[{self.client_address[0]}] REQ >> {comando}")
            resposta = processar_comando(comando)
            print(f"[{self.client_address[0]}] RES << {resposta}\n")

            self.send_response(200)
            self.send_header("Content-type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps({"resposta": resposta}).encode('utf-8'))
        else:
            self.send_error(404)

if __name__ == "__main__":
    server = ThreadingHTTPServer((HOST, PORT), AgendamentoHandler)
    print(f"=== SERVIDOR DE AGENDAMENTO RODANDO EM http://{HOST}:{PORT} ===")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor encerrado.")
        server.server_close()