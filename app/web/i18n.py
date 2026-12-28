"""Small server-side translation catalog for the portal interface."""
from __future__ import annotations

TRANSLATIONS = {
    'en': {
        'installations': 'Installations', 'collectors': 'Collectors', 'help': 'Help', 'settings': 'Settings',
        'new_installation': 'New installation', 'search': 'Search', 'platform': 'Platform',
        'status': 'Status', 'updated': 'Updated', 'versions': 'Versions', 'download_word': 'Download Word',
        'download_pdf': 'Download PDF', 'save_generate': 'Save & generate new version', 'cancel': 'Cancel',
        'language': 'Language', 'theme': 'Theme', 'light': 'Light', 'dark': 'Dark', 'system': 'System',
        'edit_questions': 'Edit installation questions', 'edit_cover': 'Edit cover & installation details',
        'update_files': 'Update collection files & logo', 'optional_details': 'Optional details',
        'load_process': 'Load and process', 'customer_logo': 'Customer logo', 'installation_name': 'Installation name',
        'report_author': 'Report author', 'no_incidents': 'No incidents were reported.',
        'select_option': 'Select an option', 'required': 'required', 'optional': 'optional',
        'english': 'English', 'portuguese': 'Português', 'all_platforms': 'All platforms',
        'customer': 'Customer', 'environment': 'Environment', 'created': 'Created', 'revision': 'Revision',
        'latest': 'Latest', 'platform_viya': 'SAS Viya 4', 'platform_sas94': 'SAS 9.4 Linux',
        'upload_collection': 'Upload collection files', 'drop_files': 'Drop files or select from your computer.',
        'replace_logo': 'Replace logo', 'overview': 'Overview', 'report_versions': 'Report versions',
        'how_it_works': 'How it works', 'troubleshooting': 'Troubleshooting',
    },
    'pt': {
        'installations': 'Instalações', 'collectors': 'Coletores', 'help': 'Ajuda', 'settings': 'Definições',
        'new_installation': 'Nova instalação', 'search': 'Pesquisar', 'platform': 'Plataforma',
        'status': 'Estado', 'updated': 'Atualizada', 'versions': 'Versões', 'download_word': 'Descarregar Word',
        'download_pdf': 'Descarregar PDF', 'save_generate': 'Guardar e gerar nova versão', 'cancel': 'Cancelar',
        'language': 'Idioma', 'theme': 'Tema', 'light': 'Claro', 'dark': 'Escuro', 'system': 'Sistema',
        'edit_questions': 'Editar perguntas da instalação', 'edit_cover': 'Editar capa e detalhes',
        'update_files': 'Atualizar recolhas e logótipo', 'optional_details': 'Detalhes opcionais',
        'load_process': 'Carregar e processar', 'customer_logo': 'Logótipo do cliente', 'installation_name': 'Nome da instalação',
        'report_author': 'Autor do relatório', 'no_incidents': 'Não foram reportados incidentes.',
        'select_option': 'Selecione uma opção', 'required': 'obrigatório', 'optional': 'opcional',
        'english': 'English', 'portuguese': 'Português', 'all_platforms': 'Todas as plataformas',
        'customer': 'Cliente', 'environment': 'Ambiente', 'created': 'Criada', 'revision': 'Revisão',
        'latest': 'Mais recente', 'platform_viya': 'SAS Viya 4', 'platform_sas94': 'SAS 9.4 Linux',
        'upload_collection': 'Carregar ficheiros de recolha', 'drop_files': 'Arraste os ficheiros ou selecione no computador.',
        'replace_logo': 'Substituir logótipo', 'overview': 'Resumo', 'report_versions': 'Versões do relatório',
        'how_it_works': 'Como funciona', 'troubleshooting': 'Resolução de problemas',
    },
}


def language(value: str | None) -> str:
    return value if value in TRANSLATIONS else 'en'


def translate(value: str, lang: str = 'en') -> str:
    return TRANSLATIONS.get(language(lang), TRANSLATIONS['en']).get(value, value)
