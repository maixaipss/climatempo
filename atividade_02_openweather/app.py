import os
from datetime import datetime
import pandas as pd
import plotly.express as px
import requests
import streamlit as st

st.set_page_config(
    page_title="Condicoes Meteorologicas - OpenWeather",
    layout="wide",
)

WEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"
FORECAST_URL = "https://api.openweathermap.org/data/2.5/forecast"
DEFAULT_KEY = "a2d5465c3980b597a789b91e91b72dbd"


def obter_api_key() -> str:
    # Busca a chave no st.secrets, variavel de ambiente ou fallback configurado
    try:
        if "OPENWEATHER_API_KEY" in st.secrets:
            return st.secrets["OPENWEATHER_API_KEY"]
    except Exception:
        pass
    return os.getenv("OPENWEATHER_API_KEY", DEFAULT_KEY)


def consultar_clima_atual(cidade: str, api_key: str):
    params = {
        "q": cidade.strip(),
        "appid": api_key,
        "units": "metric",
        "lang": "pt_br",
    }
    try:
        resp = requests.get(WEATHER_URL, params=params, timeout=10)
        if resp.status_code == 404:
            return None, f"Cidade '{cidade}' nao encontrada."
        if resp.status_code == 401:
            return None, "Chave de API invalida ou ainda nao ativada."
        resp.raise_for_status()
        return resp.json(), None
    except requests.exceptions.Timeout:
        return None, "Tempo limite excedido ao consultar o OpenWeather."
    except requests.exceptions.RequestException as err:
        return None, f"Erro de conexao: {err}"
    except ValueError:
        return None, "Resposta invalida recebida da API."


def consultar_previsao(cidade: str, api_key: str):
    params = {
        "q": cidade.strip(),
        "appid": api_key,
        "units": "metric",
        "lang": "pt_br",
    }
    try:
        resp = requests.get(FORECAST_URL, params=params, timeout=10)
        resp.raise_for_status()
        dados = resp.json()
    except Exception as err:
        return pd.DataFrame(), f"Nao foi possivel obter a previsao: {err}"

    registros = []
    for item in dados.get("list", []):
        dt = datetime.fromtimestamp(item["dt"])
        registros.append(
            {
                "Data/Hora": dt,
                "Dia": dt.strftime("%d/%m"),
                "Temperatura (°C)": item["main"]["temp"],
                "Minima (°C)": item["main"]["temp_min"],
                "Maxima (°C)": item["main"]["temp_max"],
                "Umidade (%)": item["main"]["humidity"],
                "Descricao": item["weather"][0]["description"].capitalize(),
                "Icone": item["weather"][0]["icon"],
            }
        )

    return pd.DataFrame(registros), None


def renderizar_clima_atual(dados: dict):
    nome_local = f"{dados['name']}, {dados['sys'].get('country', '')}"
    clima = dados["weather"][0]
    icone_url = f"https://openweathermap.org/img/wn/{clima['icon']}@2x.png"

    col_info, col_icone = st.columns([4, 1])
    with col_info:
        st.subheader(nome_local)
        st.write(f"Condicao atual: **{clima['description'].capitalize()}**")
    with col_icone:
        st.image(icone_url, width=80)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Temperatura", f"{dados['main']['temp']:.1f} °C")
    c2.metric("Sensacao termica", f"{dados['main']['feels_like']:.1f} °C")
    c3.metric("Umidade", f"{dados['main']['humidity']}%")
    c4.metric("Vento", f"{dados['wind']['speed'] * 3.6:.1f} km/h")
    c5.metric("Pressao", f"{dados['main']['pressure']} hPa")


def renderizar_previsao(df: pd.DataFrame):
    st.subheader("Previsao para os proximos 5 dias")

    fig = px.line(
        df,
        x="Data/Hora",
        y="Temperatura (°C)",
        markers=True,
        title="Variacao prevista de temperatura (intervalos de 3 horas)",
    )
    fig.update_traces(line_width=3)
    st.plotly_chart(fig, use_container_width=True)

    resumo_diario = (
        df.groupby("Dia", sort=False)
        .agg(
            Minima=("Minima (°C)", "min"),
            Maxima=("Maxima (°C)", "max"),
            Umidade_Media=("Umidade (%)", "mean"),
            Condicao=("Descricao", lambda x: x.mode().iloc[0]),
        )
        .reset_index()
    )
    resumo_diario["Minima"] = resumo_diario["Minima"].round(1)
    resumo_diario["Maxima"] = resumo_diario["Maxima"].round(1)
    resumo_diario["Umidade_Media"] = resumo_diario["Umidade_Media"].round(0).astype(int)
    resumo_diario.columns = ["Dia", "Minima (°C)", "Maxima (°C)", "Umidade Media (%)", "Condicao Predominante"]

    st.dataframe(resumo_diario, use_container_width=True, hide_index=True)


def main():
    st.title("Consulta de Condicoes Meteorologicas")
    st.caption("Dados climaticos em tempo real e previsao estendida via OpenWeather API.")

    api_key = obter_api_key()
    if not api_key:
        st.error("Chave da API OpenWeather nao configurada.")
        st.stop()

    with st.form("form_clima"):
        cidade = st.text_input("Informe o nome da cidade", value="Belo Horizonte")
        buscar = st.form_submit_button("Consultar")

    if buscar or cidade:
        if not cidade.strip():
            st.warning("Digite o nome de uma cidade.")
            return

        dados_atuais, erro_atual = consultar_clima_atual(cidade, api_key)
        if erro_atual:
            st.error(erro_atual)
            return

        renderizar_clima_atual(dados_atuais)
        st.divider()

        df_prev, erro_prev = consultar_previsao(cidade, api_key)
        if erro_prev:
            st.warning(erro_prev)
        elif not df_prev.empty:
            renderizar_previsao(df_prev)


if __name__ == "__main__":
    main()
