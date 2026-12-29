"""Base de dados FICTÍCIA do Ministério do Meio Ambiente (apenas para fins acadêmicos)."""

DADOS = {
    1: {
        "titulo": "Resumo público - fiscalização de agrotóxicos",
        "colunas": ["Estado", "Propriedades fiscalizadas", "Autuações (ano)"],
        "linhas": [
            ["São Paulo", 412, 37],
            ["Mato Grosso", 689, 91],
            ["Paraná", 354, 28],
            ["Goiás", 298, 44],
        ],
    },
    2: {
        "titulo": "Propriedades rurais com agrotóxicos proibidos (restrito a diretores)",
        "colunas": ["Propriedade", "Município/UF", "Substância proibida", "Situação"],
        "linhas": [
            ["Faz. Santa Aurora", "Sorriso/MT", "Substância A", "Auto de infração"],
            ["Sítio Três Rios", "Bauru/SP", "Substância B", "Em investigação"],
            ["Faz. Boa Esperança", "Rio Verde/GO", "Substância A", "Multa aplicada"],
            ["Agro Vale Verde", "Londrina/PR", "Substância C", "Em investigação"],
        ],
    },
    3: {
        "titulo": "Informações estratégicas (exclusivo do Ministro)",
        "colunas": ["Operação", "Região", "Impacto estimado", "Prazo"],
        "linhas": [
            ["Operação Nascente", "Bacia do Tietê", "Contaminação de lençol freático", "30 dias"],
            ["Operação Maré Limpa", "Litoral Sul", "Contaminação de rios e foz", "60 dias"],
            ["Operação Cerrado Vivo", "Centro-Oeste", "Contaminação de aquífero", "90 dias"],
        ],
    },
}
