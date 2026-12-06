from typing import List


def _exclude_any_depth(dir_name: str, ext: str = "") -> List[str]:
    return [
        f"{dir_name}/*{ext}",
        f"{dir_name}/**/*{ext}",
        f"**/{dir_name}/*{ext}",
        f"**/{dir_name}/**/*{ext}",
    ]


def compute_exclude_patterns(config) -> List[str]:
    return [
        config.syms["BUILD__DIRS__BUILD"].str_value + "/**",
        "README.md",
        ".[!.]*",
        "..?*",
        "**/.[!.]*",
        "**/..?*",
        *_exclude_any_depth(".git"),
        *_exclude_any_depth(".venv"),
        *_exclude_any_depth("_attachments"),
        *_exclude_any_depth("_listings"),
        *_exclude_any_depth("_unused"),
        *_exclude_any_depth(config.syms["I18N__DIR_LOCALES"].str_value),
    ]
