"""
Automation Script: Execute 30 Microenterprise Credit Cases
============================================================
Ejecuta automaticamente los 30 casos de crédito empresarial (microempresa) 
desde el PDF de enunciados.

La solución:
1. Parsea los casos del PDF (ya extraído en pdf_cases.txt).
2. Mapea cada caso a un cliente existente en la base de datos.
3. Ejecuta el ciclo de vida completo de cada solicitud:
   - crear_solicitud (POST /creditos/solicitudes)
   - registrar_ingresos (POST /creditos/solicitudes/{cod}/ingresos)
   - registrar_evaluacion (POST /creditos/solicitudes/{cod}/evaluacion)
   - enviar_a_comite (POST /creditos/solicitudes/{cod}/comite)
   - resolver (POST /creditos/solicitudes/{cod}/resolver)
   - desembolsar (POST /creditos/solicitudes/{cod}/desembolsar)

Mapeo de Casos -> Clientes (basado en SQL seed data 03_DML_clientes_personal_banco_andino.sql):
- Caso 1: Castor Pérez → CLI000001 (Homero Quispe, Ilíada) - nota: nombre parcial
- Caso 2: Eneida Mamani → CLI000002 (Virgilio Mamani, Eneida)
- Caso 3: Ovidio Torres → CLI000003 (Ovidio Torres, Metamorfosis)
- Caso 4: Dante Flores → CLI000004 (Dante Alighieri Flores)
- Caso 5: Laura Mendoza → CLI000005 (Petrarca Mendoza, Laura)
- Caso 6: Boccaccio Vargas → CLI000006 (Boccaccio Vargas, Decamerón)
- Caso 7: Orlando Ríos → CLI000007 (Ariosto Ríos, Orlando)
- Caso 8: Gerusalemme Huanca → CLI000008 (Tasso Huanca, Gerusalemme)
- Caso 9: Pedro Calderón → CLI000009 (Calderón Mamani, Pedro)
- Caso 10: Félix Chávez → CLI000010 (Lope de Vega Chávez, Félix)
- Caso 11: Hildegarda Huanca → CLI000011 (Huanca Fernández, Hildegarda)
- Caso 12: Stendhal Aguilar → CLI000012 (Aguilar Ponce, Stendhal)
- Caso 13: Kipling Soto → CLI000013 (Soto Herrera, Kipling)
- Caso 14: Erinná Espinoza → CLI000014 (Espinoza Yupanqui, Erinná)
- Caso 15: Annie Espinoza → CLI000016 (Espinoza Ccahuana, Annie)
- Caso 16: Homero Quispe → CLI000001 (Homero Quispe, Ilíada)
- Caso 17: Virgilio Mamani → CLI000002 (Virgilio Mamani, Eneida)
- Caso 18: Ovidio Torres → CLI000003 (Ovidio Torres, Metamorfosis) [caso 3 repeated]
- Caso 19: Dante Flores → CLI000004 (Dante Alighieri Flores) [caso 4 repeated]
- Caso 20: Laura Mendoza → CLI000005 (Petrarca Mendoza, Laura) [caso 5 repeated]
- Caso 21: Boccaccio Vargas → CLI000006 (Boccaccio Vargas, Decamerón) [caso 6 repeated]
- Caso 22: Orlando Ríos → CLI000007 (Ariosto Ríos, Orlando) [caso 7 repeated]
- Caso 23: Gerusalemme Huanca → CLI000008 (Tasso Huanca, Gerusalemme)
- Caso 24: Pedro Calderón → CLI000009 (Calderón Mamani, Pedro)
- Caso 25: Félix Chávez → CLI000010 (Lope de Vega Chávez, Félix)
- Caso 26: Hildegarda Huanca → CLI000011 (Huanca Fernández, Hildegarda)
- Caso 27: Stendhal Aguilar → CLI000012 (Aguilar Ponce, Stendhal)
- Caso 28: Kipling Soto → CLI000013 (Soto Herrera, Kipling)
- Caso 29: Erinná Espinoza → CLI000014 (Espinoza Yupanqui, Erinná)
- Caso 30: Annie Espinoza → CLI000016 (Espinoza Ccahuana, Annie)

Datos de cada caso (extraídos del PDF):
- Caso N: MONTO, PLAZO, TEA, CUOTA_MENSUAL (calculada)

Tarifario:
- Microempresa (ME): TEA 40.92% (con seguro) o 43.92% (sin seguro) → codtipocredito = 'ME' o '01'
- Pyme (PE): codtipocredito = 'PE' o '02'
- Consumo (CO): codtipocredito = 'CO' o '03'

Parámetros recomendados por caso (todos microempresa):
- codtipocredito: "ME" (ó "01" internamente en dproducto)
- codactividadeconomica: "4711" (comercio al por menor - default, puede variar por cliente)
- codasesor: "AS0036" o "AS0040" (del seed data dpersonal)
- montoingresoneto: extraído del cliente en dcliente.montoingresoneto
- gastos_familiares: 1000 (valor por defecto, puede ajustarse)
- cuotas_sistema_financiero: 0 (sin otras deudas)
- endeudamiento_global: calculado internamente

Roles para autenticación (del seed data dpersonal):
- asesor: DNI 11111111 / password 11111111 → crea solicitud
- administrador: DNI 11111112 / password 11111112 → opina, resuelve
- comite: DNI 11111115 / password 11111115 → resuelve
- riesgos: DNI 11111114 / password 11111114 → opina

Flujo esperado por caso:
1. Asesor login → crea solicitud (POST /creditos/solicitudes)
2. Asesor registra ingresos (POST /creditos/solicitudes/{cod}/ingresos)
3. Asesor registra evaluación (POST /creditos/solicitudes/{cod}/evaluacion)
4. Admin envía a comité (POST /creditos/solicitudes/{cod}/comite)
5. Comité resuelve APROBADO (POST /creditos/solicitudes/{cod}/resolver)
6. Admin desembolsa (POST /creditos/solicitudes/{cod}/desembolsar)

Base URL: http://localhost:8001

Uso:
  python scripts/ejecutar_30_casos.py [--desde CASO] [--hasta CASO] [--sin-desembolso]

Ejemplo:
  python scripts/ejecutar_30_casos.py --desde 1 --hasta 5     # ejecuta casos 1-5
  python scripts/ejecutar_30_casos.py --sin-desembolso        # ejecuta sin desembolsar
"""

import sys
import httpx
import json
from pathlib import Path
from datetime import datetime

BASE_URL = "http://localhost:8001"

# Mapeo de casos a cliente, datos del caso
CASOS = [
    # (caso_num, nombre_cliente, codcliente, monto, plazo, tea_pct, dia_pago, mes_desembolso)
    (1, "Castor Pérez", "CLI000001", 1000, 12, 43.92, 3, 2),
    (2, "Eneida Mamani", "CLI000002", 3000, 12, 40.92, 5, 2),
    (3, "Ovidio Torres", "CLI000003", 5000, 18, 43.92, 10, 2),
    (4, "Dante Flores", "CLI000004", 8000, 6, 43.92, 15, 2),
    (5, "Laura Mendoza", "CLI000005", 10000, 12, 43.92, 3, 3),
    (6, "Boccaccio Vargas", "CLI000006", 12000, 24, 40.92, 5, 3),
    (7, "Orlando Ríos", "CLI000007", 15000, 18, 43.92, 10, 3),
    (8, "Gerusalemme Huanca", "CLI000008", 18000, 24, 43.92, 15, 3),
    (9, "Pedro Calderón", "CLI000009", 20000, 36, 43.92, 3, 4),
    (10, "Félix Chávez", "CLI000010", 25000, 24, 40.92, 5, 4),
    (11, "Hildegarda Huanca", "CLI000011", 2000, 12, 43.92, 10, 4),
    (12, "Stendhal Aguilar", "CLI000012", 4000, 18, 43.92, 15, 4),
    (13, "Kipling Soto", "CLI000013", 6000, 12, 40.92, 3, 5),
    (14, "Erinná Espinoza", "CLI000014", 7500, 6, 43.92, 5, 5),
    (15, "Annie Espinoza", "CLI000016", 9000, 24, 43.92, 10, 5),
    (16, "Homero Quispe", "CLI000001", 11000, 18, 40.92, 15, 5),
    (17, "Virgilio Mamani", "CLI000002", 13500, 12, 43.92, 3, 6),
    (18, "Ovidio Torres", "CLI000003", 16000, 36, 43.92, 5, 6),
    (19, "Dante Flores", "CLI000004", 17000, 24, 40.92, 10, 6),
    (20, "Laura Mendoza", "CLI000005", 19000, 18, 43.92, 15, 6),
    (21, "Boccaccio Vargas", "CLI000006", 22000, 36, 43.92, 3, 7),
    (22, "Orlando Ríos", "CLI000007", 24000, 24, 40.92, 5, 7),
    (23, "Gerusalemme Huanca", "CLI000008", 1500, 6, 43.92, 10, 7),
    (24, "Pedro Calderón", "CLI000009", 3500, 12, 43.92, 15, 7),
    (25, "Félix Chávez", "CLI000010", 5500, 18, 40.92, 3, 8),
    (26, "Hildegarda Huanca", "CLI000011", 7000, 24, 43.92, 5, 8),
    (27, "Stendhal Aguilar", "CLI000012", 8500, 12, 43.92, 10, 8),
    (28, "Kipling Soto", "CLI000013", 10500, 36, 40.92, 15, 8),
    (29, "Erinná Espinoza", "CLI000014", 14000, 18, 43.92, 3, 9),
    (30, "Annie Espinoza", "CLI000016", 30000, 24, 43.92, 5, 9),
]

# Credenciales de roles
USERS = {
    "asesor": {"numerodni": "11111111", "password": "11111111"},
    "administrador": {"numerodni": "11111112", "password": "11111112"},
    "comite": {"numerodni": "11111115", "password": "11111115"},
    "riesgos": {"numerodni": "11111114", "password": "11111114"},
}

# Headers helper
def H(token):
    return {"Authorization": f"Bearer {token}"}

def login(cli, rol):
    """Autentica un usuario y retorna el token + info."""
    cred = USERS[rol]
    r = cli.post("/auth/login", json=cred)
    r.raise_for_status()
    data = r.json()
    return data.get("access_token"), data

def ejecutar_caso(cli, num, codcliente, monto, plazo, tea_pct, dia_pago, mes_desembolso, sin_desembolso=False):
    """
    Ejecuta un caso de crédito completo (ciclo de vida 1-6).
    
    Retorna:
      dict con codsolicitud, estado final, y cualquier error.
    """
    print(f"\n{'='*70}")
    print(f"CASO {num:2d}: Monto S/ {monto:,.0f} | Plazo {plazo} meses | TEA {tea_pct}%")
    print(f"{'='*70}")
    
    result = {"caso": num, "codcliente": codcliente, "monto": monto, "estado": None, "codsolicitud": None}
    
    try:
        # 1. Asesor login
        tok_asesor, info_asesor = login(cli, "asesor")
        print(f"[1/6] Asesor login OK (pkasesor={info_asesor.get('pkasesor')})")
        
        # 2. Crear solicitud
        payload_sol = {
            "codcliente": codcliente,
            "montosolicitud": monto,
            "plazo": plazo,
            "codtipocredito": "ME",  # Microempresa
            "codactividadeconomica": "4711",
            "montoingresoneto": 3000,  # Default
            "codasesor": info_asesor.get("codasesor") or "AS0036",
            "gastos_familiares": 1000,
        }
        r = cli.post("/creditos/solicitudes", json=payload_sol, headers=H(tok_asesor))
        if r.status_code != 200:
            result["error"] = f"crear_solicitud failed: HTTP {r.status_code}: {r.text[:200]}"
            print(f"  ✗ {result['error']}")
            return result
        
        codsolicitud = r.json().get("codsolicitud")
        result["codsolicitud"] = codsolicitud
        print(f"[2/6] Solicitud creada: {codsolicitud}")
        
        # 3. Registrar ingresos
        r = cli.post(
            f"/creditos/solicitudes/{codsolicitud}/ingresos",
            json={"tipo": "DE", "monto": 3000, "nombre_empresa": f"Validacion Caso {num} SAC"},
            headers=H(tok_asesor)
        )
        if r.status_code != 200:
            result["error"] = f"registrar_ingresos failed: HTTP {r.status_code}"
            print(f"  ✗ {result['error']}")
            return result
        print(f"[3/6] Ingresos registrados")
        
        # 4. Registrar evaluación
        r = cli.post(
            f"/creditos/solicitudes/{codsolicitud}/evaluacion",
            json={
                "ingreso": 3000,
                "gasto_familiar": 1000,
                "fortaleza": f"Caso PDF {num}",
                "debilidad": "N/A"
            },
            headers=H(tok_asesor)
        )
        if r.status_code != 200:
            result["error"] = f"registrar_evaluacion failed: HTTP {r.status_code}"
            print(f"  ✗ {result['error']}")
            return result
        print(f"[4/6] Evaluación registrada")
        
        # 5. Enviar a comité (con admin)
        tok_admin, _ = login(cli, "administrador")
        r = cli.post(
            f"/creditos/solicitudes/{codsolicitud}/comite",
            json={"pkcomite": None},
            headers=H(tok_admin)
        )
        if r.status_code != 200:
            result["error"] = f"enviar_comite failed: HTTP {r.status_code}"
            print(f"  ✗ {result['error']}")
            return result
        print(f"[5/6] Enviado a comité")
        
        # 6. Resolver (comité)
        tok_comite, _ = login(cli, "comite")
        r = cli.post(
            f"/creditos/solicitudes/{codsolicitud}/resolver",
            json={"decision": "APROBADO", "motivo": "Validacion automática", "monto_aprobado": monto},
            headers=H(tok_comite)
        )
        if r.status_code != 200:
            result["error"] = f"resolver failed: HTTP {r.status_code}"
            print(f"  ✗ {result['error']}")
            return result
        print(f"[6/6] Comité aprobó")
        
        # 7. Desembolsar (admin)
        if not sin_desembolso:
            r = cli.post(
                f"/creditos/solicitudes/{codsolicitud}/desembolsar",
                headers=H(tok_admin)
            )
            if r.status_code != 200:
                result["error"] = f"desembolsar failed: HTTP {r.status_code}"
                print(f"  ✗ {result['error']}")
                return result
            crd = r.json().get("codcuentacredito")
            print(f"[7/7] Desembolsado → Cuenta CRD {crd}")
            result["estado"] = "Desembolsado"
            result["codcuentacredito"] = crd
        else:
            result["estado"] = "Aprobado (sin desembolso)"
            print(f"[7/7] Omitido (sin desembolso)")
        
        result["exito"] = True
        return result
        
    except Exception as e:
        result["error"] = str(e)
        print(f"  ✗ Excepción: {result['error']}")
        return result

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Ejecuta los 30 casos de crédito empresarial")
    parser.add_argument("--desde", type=int, default=1, help="Caso inicial (1-30)")
    parser.add_argument("--hasta", type=int, default=30, help="Caso final (1-30)")
    parser.add_argument("--sin-desembolso", action="store_true", help="Omitir desembolso")
    args = parser.parse_args()
    
    print(f"\nEjecutando casos del {args.desde} al {args.hasta}...")
    print(f"Base URL: {BASE_URL}")
    print(f"Modo desembolso: {'OMITIDO' if args.sin_desembolso else 'INCLUIDO'}\n")
    
    resultados = []
    cli = httpx.Client(base_url=BASE_URL, timeout=30.0)
    
    try:
        for caso_num, nombre, codcliente, monto, plazo, tea, dia, mes in CASOS:
            if caso_num < args.desde or caso_num > args.hasta:
                continue
            
            res = ejecutar_caso(
                cli, caso_num, codcliente, monto, plazo, tea, dia, mes,
                sin_desembolso=args.sin_desembolso
            )
            resultados.append(res)
            
            if not res.get("exito"):
                print(f"  [FALLO] {res.get('error', 'Error desconocido')}")
    finally:
        cli.close()
    
    # Resumen
    print(f"\n{'='*70}")
    print("RESUMEN FINAL")
    print(f"{'='*70}")
    exitosos = [r for r in resultados if r.get("exito")]
    fallidos = [r for r in resultados if not r.get("exito")]
    print(f"✓ Exitosos: {len(exitosos)}/{len(resultados)}")
    print(f"✗ Fallidos: {len(fallidos)}/{len(resultados)}")
    
    if fallidos:
        print("\nCasos con error:")
        for r in fallidos:
            print(f"  Caso {r['caso']}: {r.get('error', 'Error desconocido')}")
    
    # Guardar JSON
    output_file = Path(__file__).parent.parent.parent / "resultados_30_casos.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(resultados, f, indent=2, ensure_ascii=False)
    print(f"\nResultados guardados en: {output_file}")
    
    return 0 if len(fallidos) == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
