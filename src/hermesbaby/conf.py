# -*- coding: utf-8 -*-

# pylint: skip-file

################################################################
#                                                              #
#  This file is part of HermesBaby                             #
#                       the software engineer's typewriter     #
#                                                              #
#      https://github.com/hermesbaby                           #
#                                                              #
#  Copyright (c) 2024 Alexander Mann-Wahrenberg (basejumpa)    #
#                                                              #
#  License(s)                                                  #
#                                                              #
#  - MIT for contents used as software                         #
#  - CC BY-SA-4.0 for contents used as method or otherwise     #
#                                                              #
################################################################

import fnmatch
import os
import platform
import re
import runpy
import subprocess
import sys

import requests
import shutil
import urllib3
import yaml
from hermesbaby.config_runtime import build_config_compat_from_env
from hermesbaby.exclude_patterns import compute_exclude_patterns
from hermesbaby.copyright import format_copyright
from docutils import nodes
from sphinx.addnodes import tabular_col_spec
from sphinx.builders.latex.util import ExtBabel
from docutils.parsers.rst import roles
from sphinx.util import logging

logger = logging.getLogger(__name__)

_cwd_realpath = os.path.realpath((os.environ.get("HERMESBABY_CWD")))
_conf_realpath = os.path.realpath(os.path.dirname(__file__))
_tools_realpath = os.path.realpath(os.path.join(_conf_realpath, "tools"))

##############################################################################
### Supression of Sphinx warnings ############################################
##############################################################################

##Tweak: Allow not-cacheable config values:
# Enable Usage of Sphinx 8.x and higher (unless this we needed to stick to 7.1.5)
# @see https://github.com/sphinx-doc/sphinx/issues/12300
# @see https://github.com/sphinx-doc/sphinx/pull/12203
suppress_warnings = ["config.cache"]
_part_dir = os.getenv("HERMESBABY_PART_DIR")
if _part_dir and os.path.isfile(os.path.join(_cwd_realpath, _part_dir)):
    suppress_warnings.append("toc.not_included")

import warnings
from sphinx.deprecation import RemovedInSphinx90Warning

warnings.filterwarnings("ignore", category=RemovedInSphinx90Warning)


### Collected app-setups #####################################################

# List of functions to be called by Sphinx's setup(app) function
app_setups = []


### Import project configuration ##############################################

config = build_config_compat_from_env()
if not config.syms:
    raise RuntimeError(
        "No HermesBaby CONFIG_* values found in environment. Run Sphinx via `hb` commands."
    )
if config.syms["DOC__TOCTREE_MODE_FILESYSTEM"].str_value == "y":
    # Explicit toctree directives are ignored in filesystem mode; their
    # unresolved references are warned about while parsing, before transforms.
    suppress_warnings.append("toc.not_readable")


### PATHS #####################################################################

_src_realpath = os.path.realpath(
    os.path.join(_cwd_realpath, config.syms["BUILD__DIRS__SOURCE"].str_value)
)

_config_realpath = os.path.realpath(
    os.path.join(_cwd_realpath, config.syms["BUILD__DIRS__CONFIG"].str_value)
)


def winning_config_realpath(filename: str) -> str:
    """Precedence: User overrides built-in."""

    config_realpath_user = os.path.join(_src_realpath, filename)
    config_realpath_builtin = os.path.join(_conf_realpath, filename)

    if os.path.exists(config_realpath_user):
        return config_realpath_user
    else:
        return config_realpath_builtin


###############################################################################

### SPHINX CONFIGURATION (GENERAL) ############################################
# @see https://www.sphinx-doc.org/en/master/usage/configuration.html

# The configuration values shall be placed in the same order as they are placed in the documenting manual.
# The documenting chapter of the manual shall be reflected by a section in this config file.
# The hyperlink to that chapter shall be placed in the very first line of that section.

# Helper variables which are used inside this configuration file which support a calculation of a
# configuration value shall be named so they start with an underscore ("_") so it"s obvious
# that they are local helper variables only used here.
# This is not a function by the interpreter but a common syntax hint to the programmer.

###############################################################################
### Investigte environment ####################################################
###############################################################################

# Investigate the environment variables
if False:
    f = open("env.txt", "w")
    for key, value in os.environ.items():
        f.write(f"{key}: {value}\n")
    f.close()

#
## Find the current builder ###################################################
#
# This configuration knows the following builders
#
# - "dirhtml"
# - "html"
# - "latex"
# - "revealjs"

builder = "dirhtml"
if "-b" in sys.argv:
    builder = sys.argv[sys.argv.index("-b") + 1]

### Project information #######################################################
# @see https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

# pyright: reportShadowedImports=false
import datetime
import getpass

import git
from tzlocal import get_localzone

_timezone = get_localzone()
_current_time = datetime.datetime.now(_timezone)
_formatted_time = _current_time.strftime("%Y-%m-%d %H:%M:%S")
_print_out_timestamp = f"{_formatted_time} {_current_time.tzname()}"
_year = _current_time.strftime("%Y")


_git_upstream_repo_url = None
_git_repo_version = ""
_git_commit_sha_short = "n.a."
_git_branch = "n.a."
try:
    _repo = git.Repo(_src_realpath, search_parent_directories=True)
    try:
        _git_upstream_repo_url = _repo.remotes.origin.url
    except:
        pass
    try:
        _git_repo_version = _repo.git.describe(dirty="+")
    except:
        pass
    try:
        _git_commit_sha_short = _repo.git.rev_parse(_repo.head.object.hexsha, short=8)
    except:
        pass
    try:
        _git_branch = _repo.active_branch.name
    except TypeError:
        _git_branch = "detached HEAD"
except:
    pass

_username = getpass.getuser()


_commit = _git_repo_version
if "" == _commit:
    _commit = _git_commit_sha_short

project = config.syms["DOC__PROJECT"].str_value
author = config.syms["DOC__AUTHOR"].str_value
copyright = (
    format_copyright(
        config.syms["DOC__YEAR"].str_value,
        _current_time.year,
        config.syms["DOC__AUTHOR"].str_value,
    )
)


_confidential_level = f"{config.syms['DOC__CONFIDENTIALITY_LEVEL_LABEL'].str_value}: {config.syms['DOC__CONFIDENTIALITY_LEVEL'].str_value}"

### Construct meta-data header:

_metadata = ""

if not ("live" in os.environ.get("HERMESBABY_COMMAND", "")):

    _metadata = f"commit: {_commit} | branch: {_git_branch} | built at {_print_out_timestamp} by {_username} | {_confidential_level}"
else:
    _metadata = f"commit: <commit> | branch: <branch> | built at <print_out_timestamp> by <username> | {_confidential_level}"

## Add CI information
# Indicator is the environment variable "BUILD_NUMBER" which is set by the CI/CD system.

_build_number = os.environ.get("BUILD_NUMBER")
if _build_number is not None:
    _metadata += f" | Jenkins build-no: {_build_number}"


### Make (project) information available in restructured text #################

## By using the placeholder functionality of Sphinx ###########################
# The exposed variables shall begin with "conf_" to make it clear that they are configuration variables.
rst_prolog = f"""
.. |conf_git_branch| replace:: {_git_branch}
.. |conf_metadata| replace:: {_metadata}
.. |conf_confidential_level| replace:: **{_confidential_level}**
"""


### General configuration #####################################################
# @see https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

# @see https://www.sphinx-doc.org/en/master/usage/configuration.html#confval-language
# HERMESBABY_LANGUAGE (set by `hb html/html-live/pdf/pdf-live --language`)
# overrides DOC__LANGUAGE for a single build.
language = os.environ.get("HERMESBABY_LANGUAGE") or config.syms["DOC__LANGUAGE"].str_value
locale_dirs = [config.syms["I18N__DIR_LOCALES"].str_value + '/']
gettext_compact = False

templates_path = [
    "theme_templates"
]

html_context = {}

source_suffix = [".rst", ".md", ".ipynb"]

# Any .rst files place here to be downward compatible.
# Hermesbaby focuses on (Myst) Markdown and declares reSTructured text
# as obsolete
exclude_patterns = compute_exclude_patterns(config)

## Let's expand `some string` to `some string` instead of *some string*
default_role = "code"

master_doc = os.getenv("HERMESBABY_MASTER_DOC", "index")

numfig = True


### Options for HTML output ###################################################
# @see https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

# Just initialize as a list here. To be filled from extensions below
html_static_path = ["html_static"]
html_css_files = [
    "custom.css",
]

# Just initialize as a list here. To be filled from extensions below
html_extra_path = []

html_show_sourcelink = True

html_theme = "sphinx_material"

# Override the html_theme for previewing in VSCode.
# Esbonio language server we use in VSCode for previewing crashes when using the "sphinx_material" theme.
# We use environment variable "VSCODE_CLI" to detect if we are in the VSCode environment.

if os.environ.get("VSCODE_CLI") is not None:
    pass  # html_theme = "classic"


# The theme settings are theme specific. So wrap their settings into if-clauses for easy
# switching of themes.
if "sphinx_material" == html_theme:  ###########################################
    # @eee https://bashtage.github.io/sphinx-material/customization.html

    html_sidebars = {
        "**": ["logo-text.html", "globaltoc.html", "localtoc.html", "searchbox.html"]
    }

    html_theme_options = {
        "repo_name": "Code",
        "globaltoc_depth": int(config.syms["STYLING__GLOBALTOC_DEPTH"].str_value),
        "globaltoc_collapse": "true",
        "globaltoc_includehidden": "true",
        # "localtoc_label_text": "Seiteninhalt",
        "localtoc_label_text": "Auf dieser Seite",
    }

    ## repo_url ###########################################
    html_theme_options["repo_url"] = (
        f"https://{config.syms['SCM__HOST'].str_value}/{config.syms['SCM__OWNER_KIND'].str_value}/{config.syms['SCM__OWNER'].str_value}/repos/{config.syms['SCM__REPO'].str_value}/browse"
    )

    if "" != config.syms["SCM__REPO__URL_GIT_CLIENT"].str_value:
        html_theme_options["repo_url"] = config.syms[
            "SCM__REPO__URL_GIT_CLIENT"
        ].str_value

    ## nav_title ##########################################
    html_theme_options["nav_title"] = config.syms["DOC__TITLE"].str_value

    if "" != config.syms["STYLING__COLOR_PRIMARY"].str_value:
        html_theme_options["color_primary"] = config.syms[
            "STYLING__COLOR_PRIMARY"
        ].str_value

    if "" != config.syms["STYLING__COLOR_ACCENT"].str_value:
        html_theme_options["color_accent"] = config.syms[
            "STYLING__COLOR_ACCENT"
        ].str_value

    html_title = f"{_metadata}"

elif "classic" == html_theme:  #################################################
    html_sidebars = {"**": []}

elif "pydata_sphinx_theme" == html_theme:  #####################################
    html_theme_options = {"show_toc_level": 2}

    pass

else:
    pass


### Access control for publish on Apache 2 ####################################

web_root_dir = os.path.join(_src_realpath, "web_root")
if os.path.exists(web_root_dir):
    html_extra_path.append(web_root_dir)

# In case the file web_root_dir / .htaccess does not exist, then we create a .htaccess file with the htaccess_default_content in the target directory which is the root folder of the output directory. We do this only in case the builder is "html":

# No access to anybody
htaccess_default_content = """
<RequireAny>
</RequireAny>
"""

def setup_app__htaccess(app):
    app.connect("builder-inited", _htaccess_on_builder_inited)

app_setups.append(setup_app__htaccess)

def _htaccess_on_builder_inited(app):

    if app.builder.name == "dirhtml" or app.builder.name == "html":
        htaccess_path = os.path.join(app.outdir, ".htaccess")
        if not os.path.exists(htaccess_path):
            with open(htaccess_path, "w") as f:
                f.write(htaccess_default_content)


### Options for latex / PDF output ############################################
# @see https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-latex-output
# @see more settings at https://www.sphinx-doc.org/en/master/latex.html#the-latex-elements-configuration-setting

# Handle unicode characters properly
latex_engine = "lualatex"

# Miktex doesn't work with Xindy, :-(
latex_use_xindy = False


# Place metadata (build information) on the title page instead of the date.
if builder == "latex":
    _metadata_latex = _metadata.replace('\\', '\\textbackslash{}').replace('_', '\\_').replace('&', '\\&').replace('%', '\\%').replace('$', '\\$').replace('#', '\\#').replace('{', '\\{').replace('}', '\\}').replace('~', '\\textasciitilde{}').replace('^', '\\textasciicircum{}')

    today = _metadata_latex

# Split tables across pages when needed
latex_table_style = ["longtable"]

# Reuse the global ToC depth for LaTeX/PDF builds as well.
# LaTeX mapping (tocdepth): 0=chapter, 1=section, 2=subsection, 3=subsubsection, ...
_latex_toc_depth = max(0, int(config.syms["STYLING__GLOBALTOC_DEPTH"].str_value) - 1)

# Platform-specific font selection for LaTeX/PDF builds
# Use fonts that are natively available on each platform
if platform.system() == "Windows":
    _latex_main_font = "Segoe UI"
    _latex_font_config = r"""
\setmainfont{Segoe UI}[
  AutoFakeBold=1.5,
  AutoFakeSlant=0.2
]"""
else:
    # Linux and other Unix-like systems
    _latex_main_font = "DejaVu Sans"
    _latex_font_config = r"""
\setmainfont{DejaVuSans}[
  Extension=.ttf,
  UprightFont=*,
  BoldFont=*-Bold,
  ItalicFont=*-Oblique,
  BoldItalicFont=*-BoldOblique,
  AutoFakeBold=1.5,
  AutoFakeSlant=0.2
]"""

latex_elements = {
    "papersize": "a4paper",
    "pointsize": "10pt",
    "maxlistdepth": "10",
    # Include LoF/LoT in PDFs (right after the ToC)
    "tableofcontents": r"""
% Ensure the ToC itself appears in the PDF outline (bookmarks pane)
\phantomsection
\ifdefined\pdfbookmark
    \pdfbookmark[0]{\contentsname}{hb-contents}%
\fi
\tableofcontents
\clearpage
% Add LoF/LoT as entries in the main ToC (localized via babel/polyglossia)
\makeatletter
\newcommand{\hbAddToC}[1]{%
    \ifdefined\chapter
        \addcontentsline{toc}{chapter}{#1}%
    \else
        \addcontentsline{toc}{section}{#1}%
    \fi
}
\makeatother
\phantomsection
\hbAddToC{\listfigurename}
% Some projects set \setcounter{tocdepth}{0} (chapters only). LaTeX uses
% the same tocdepth for \@dottedtocline, which would hide LoF/LoT entries
% (level 1). Raise tocdepth locally while rendering the lists.
\begingroup
\setcounter{tocdepth}{1}
\listoffigures
\endgroup
\clearpage
\phantomsection
\hbAddToC{\listtablename}
\begingroup
\setcounter{tocdepth}{1}
\listoftables
\endgroup
\clearpage
""",
    "preamble": r"""
% Don't complain about included PDF version being newer
\pdfinclusionerrorlevel=0

""" + (
        "% HermesBaby: keep PDF ToC depth in sync with STYLING__GLOBALTOC_DEPTH\n"
        "% (see CONFIG_STYLING__GLOBALTOC_DEPTH)\n"
        f"\\setcounter{{tocdepth}}{{{_latex_toc_depth}}}\n"
        f"\\setcounter{{secnumdepth}}{{{_latex_toc_depth}}}\n\n"
    ) + r"""

% --- Unicode support for symbols like 🢂👍😎😁👏❌👎⚕️ ---

% With lualatex/xelatex we use fontspec instead of inputenc/fontenc
\usepackage{fontspec}

% Suppress font not found errors and use fallback glyphs
\tracinglostchars=1
\suppressfontnotfounderror=1

% Line spacing
\usepackage{setspace}
\onehalfspacing

% Main text font (adapt as you like)
% Use AutoFakeBold/AutoFakeSlant to generate missing font variants
""" + _latex_font_config + r"""


% Use adjustbox package for intelligent image scaling
% Configuration: adjust these values to control image sizing
\usepackage{graphicx}
\usepackage{adjustbox}

\makeatletter
% Set screws for image sizing (tweak these as needed):
\def\HBMaxImageWidth{\linewidth}        % Maximum width (default: full text width)
\def\HBMaxImageHeight{0.90\textheight}  % Maximum height (0.65 = 65% of text height)
                                         % Decrease for more caption space, increase for larger images
\let\original@includegraphics\includegraphics
\renewcommand{\includegraphics}[2][]{%
  % adjustbox with max size: scales only if needed, preserves aspect ratio
  \begin{adjustbox}{max width=\HBMaxImageWidth,max height=\HBMaxImageHeight}%
    \original@includegraphics[#1]{#2}%
  \end{adjustbox}%
}
\makeatother


% Make tabulary columns not ridiculously narrow
% (Sphinx manual recommends overriding \tymin)
\setlength{\tymin}{1.5cm} % tweak: 1cm, 1.2cm, 2cm, ...


% Fix fancyhdr warning about headheight being too small
\setlength{\headheight}{14.5pt}
\addtolength{\topmargin}{-2.5pt}

% Be generous with line breaking to avoid overfull boxes
\emergencystretch=3em
\sloppy

% --- Make admonitions render consistently across TeX distributions ---
% Some TeX installations (often TeX Live) use a tcolorbox-based definition of
% Sphinx's sphinxadmonition environment, while others (often MiKTeX) fall back
% to a simpler rule-based layout. To avoid platform-specific look & feel,
% override the environment to a minimal horizontal-rule style.
\makeatletter
\renewenvironment{sphinxadmonition}[2]{%
        \par\addvspace{1.0ex}%
        \noindent\hrule height 0.4pt\relax\par
        \noindent\textbf{#2}\hspace{0.75em}\ignorespaces
}{%
        \par\noindent\hrule height 0.4pt\relax\par
        \addvspace{1.0ex}%
}%

% Render sphinx.ext.todo blocks consistently as well.
% The argument (#1) contains the localized title (e.g. "Zu tun:" vs "Todo:")
% and may include a \label{...}; \label does not typeset, so it's safe to keep.
\renewenvironment{sphinxtodo}[1]{%
    \par\addvspace{1.0ex}%
    \noindent\hrule height 0.4pt\relax\par
    \noindent\textbf{#1}\hspace{0.75em}\ignorespaces
}{%
    \par\noindent\hrule height 0.4pt\relax\par
    \addvspace{1.0ex}%
}%
\makeatother
""",
}

# Select LaTeX document language based on the resolved `language`
# (from CONFIG_DOC__LANGUAGE, or a `--language` override) so a per-invocation override is honored
# here too, not just for translation lookup.
# This affects hyphenation/line-breaking only (does not change table generation).
#
# IMPORTANT: this must run for every language configured via I18N__LANGUAGES,
# not just the two built into DOC__LANGUAGE (en/de). Any
# language left without an explicit \selectlanguage here never gets one, so
# babel's \languagename stays at its uninitialized "nil" placeholder when our
# custom "tableofcontents" hook (which localizes the LoF/LoT captions) runs
# before \begin{document}'s own automatic language selection -- causing a
# "Package babel Error: You haven't defined the language 'nil' yet" crash
# while writing/reading the .toc.
if builder == "latex":
    # Resolve the ISO 639-1 / BCP 47 code (as used by DOC__LANGUAGE /
    # I18N__LANGUAGES / --language) to its classic TeX/Babel language name
    # using the same table Sphinx itself uses to generate the default babel
    # setup (docutils.writers.latex2e.Babel.language_codes, ~60 languages,
    # covers e.g. "de" -> "ngerman" already) -- so any language Sphinx/babel
    # supports works here too, without listing it out ourselves.
    _babel_lang = ExtBabel(language, use_polyglossia=False).language if language else ""

    if _babel_lang:
        if _babel_lang == "ngerman":
            latex_elements["babel"] = rf"""
\usepackage[ngerman,shorthands=off]{{babel}}
\selectlanguage{{ngerman}}
"""
        else:
            latex_elements["babel"] = rf"""
\usepackage[provide=*]{{babel}}
\babelprovide[main]{{{_babel_lang}}}
\selectlanguage{{{_babel_lang}}}
"""


def _latex_add_global_colspec(app, doctree, docname):
    """
    For every table, add a tabular_col_spec that:
    - For longtables: uses p{} columns with intelligent width distribution
      (narrower columns for short content, wider for longer content)
    - For regular tables: uses tabulary 'L' columns for automatic width
    """
    for table in doctree.traverse(nodes.table):
        parent = table.parent

        # Skip if there is already a colspec for this table
        existing = [
            n for n in parent.children
            if isinstance(n, tabular_col_spec)
        ]
        if existing:
            continue

        # Determine number of columns from the first row
        first_row = table.next_node(nodes.row)
        if first_row is None:
            continue
        ncols = sum(
            1 for child in first_row.children
            if isinstance(child, nodes.entry)
        )
        if ncols == 0:
            continue

        # Check if this table will be rendered as longtable
        is_longtable = "longtable" in table.get("classes", [])

        if is_longtable:
            # For longtable, we need to use p{} columns with intelligent widths
            # Analyze content to estimate relative column widths
            column_weights = _estimate_column_widths(table, ncols)

            # Distribute available width based on weights
            # Use less than full linewidth to account for:
            # - column separators (|)
            # - padding (\tabcolsep on each side of each column)
            # - slight margin for safety
            # Empirically, 0.88 works well for tables with 5 columns
            available_width = 0.88
            total_weight = sum(column_weights)
            widths = [available_width * (w / total_weight) for w in column_weights]

            spec = "|" + "|".join(
                f"p{{{width:.3f}\\linewidth}}"
                for width in widths
            ) + "|"
        else:
            # For regular tables, analyze content and use p{} columns too
            # This is more reliable than tabulary in all contexts
            column_weights = _estimate_column_widths(table, ncols)
            available_width = 0.88
            total_weight = sum(column_weights)
            widths = [available_width * (w / total_weight) for w in column_weights]

            spec = "|" + "|".join(
                f"p{{{width:.3f}\\linewidth}}"
                for width in widths
            ) + "|"

        colspec = tabular_col_spec()
        colspec["spec"] = spec
        idx = parent.index(table)
        parent.insert(idx, colspec)


def _estimate_column_widths(table: nodes.table, ncols: int) -> list:
    """
    Estimate relative widths for table columns based on content length.
    Returns a list of weights (relative widths) for each column.
    """
    # Collect text content from all cells in each column
    column_texts = [[] for _ in range(ncols)]

    for row in table.traverse(nodes.row):
        col_idx = 0
        for entry in row.traverse(nodes.entry):
            if col_idx < ncols:
                # Get all text content from this cell
                text = entry.astext()
                column_texts[col_idx].append(text)
                col_idx += 1

    # Calculate weight for each column based on average text length
    # and maximum text length (to handle both typical and extreme cases)
    weights = []
    for col_texts in column_texts:
        if not col_texts:
            weights.append(1.0)  # Default weight
            continue

        # Calculate average and max text length
        text_lengths = [len(text) for text in col_texts]
        avg_length = sum(text_lengths) / len(text_lengths) if text_lengths else 0
        max_length = max(text_lengths) if text_lengths else 0

        # Weight is a combination of average (70%) and max (30%)
        # This gives preference to typical content while respecting outliers
        weight = 0.7 * avg_length + 0.3 * max_length

        # Minimum weight to avoid extremely narrow columns
        weight = max(weight, 20)

        weights.append(weight)

    return weights

def _is_nested(table: nodes.table) -> bool:
    # Check if this table has any ancestor table (walking up the tree)
    parent = table.parent
    while parent is not None:
        if isinstance(parent, nodes.table):
            return True
        parent = getattr(parent, 'parent', None)

    # Check if this table contains any child tables
    return bool(list(table.traverse(nodes.table, include_self=False)))

def _table_dimensions(table: nodes.table) -> tuple[int, int]:
    rows = [row for row in table.traverse(nodes.row)]
    n_rows = len(rows)
    max_cols = 0
    for row in rows:
        cols = [e for e in row.children if isinstance(e, nodes.entry)]
        max_cols = max(max_cols, len(cols))
    return n_rows, max_cols

def _latex_force_all_non_nested_tables_longtable(app, doctree, docname):
    for table in doctree.traverse(nodes.table):
        if _is_nested(table):
            continue

        n_rows, n_cols = _table_dimensions(table)

        # Check if table contains complex content that tabulary can't handle
        has_nested_table = bool(list(table.traverse(nodes.table, include_self=False)))
        has_math = bool(list(table.traverse(nodes.math)))

        # Force longtable if:
        # - Table has nested tables (tabulary can't handle nesting)
        # - Table has math content (tabulary has issues with math)
        # - Table is larger than small thresholds
        should_be_longtable = (
            has_nested_table or
            has_math or
            n_cols > 2 or
            n_rows > 6
        )

        if should_be_longtable:
            classes = table.setdefault("classes", [])
            if "longtable" not in classes:
                classes.append("longtable")


# Patch tables with no body rows (e.g., Markdown tables with only a header)
def _latex_patch_empty_body_tables(app, doctree):
    """
    For tables with a header but no body rows, forcibly append an empty row with the correct number of columns.
    Always creates a tbody if missing. Always adds at least one cell. Adds debug logging for diagnosis.

    Note: This handler is connected to 'doctree-read' event which only passes (app, doctree).
    """
    for table in doctree.traverse(nodes.table):
        tgroup = next((c for c in table.children if getattr(c, 'tagname', None) == 'tgroup'), None)
        if not tgroup:
            continue
        thead = next((c for c in tgroup.children if getattr(c, 'tagname', None) == 'thead'), None)
        tbody = next((c for c in tgroup.children if getattr(c, 'tagname', None) == 'tbody'), None)

        # Determine number of columns from thead or first row in tgroup
        n_cols = 0
        first_row = None
        if thead and thead.children:
            first_row = next((r for r in thead.children if isinstance(r, nodes.row)), None)
        if not first_row and tgroup.children:
            first_row = next((r for r in tgroup.children if isinstance(r, nodes.row)), None)
        if first_row:
            n_cols = sum(1 for e in first_row.children if isinstance(e, nodes.entry))
        # Fallback: try tgroup's 'cols' attribute (docutils convention)
        if n_cols == 0 and hasattr(tgroup, 'attributes') and 'cols' in tgroup.attributes:
            try:
                n_cols = int(tgroup.attributes['cols'])
            except Exception:
                pass
        # Fallback: try to count colspec children
        if n_cols == 0:
            n_cols = sum(1 for c in tgroup.children if getattr(c, 'tagname', None) == 'colspec')
        # Fallback: if all else fails, use 1
        if n_cols == 0:
            n_cols = 1
        # If tbody exists and has at least one row, skip (table already has a body)
        if tbody and any(isinstance(child, nodes.row) for child in tbody.children):
            continue

        # Always ensure a tbody exists
        if not tbody:
            tbody = nodes.tbody()
            # Insert tbody after thead if present, else at end
            if thead:
                idx = tgroup.children.index(thead) + 1
                tgroup.children.insert(idx, tbody)
            else:
                tgroup += tbody
        # Remove any non-row children from tbody (shouldn't be any, but just in case)
        tbody.children = [c for c in tbody.children if isinstance(c, nodes.row)]
        # Only add the empty row if tbody is empty
        if not tbody.children:
            empty_row = nodes.row()
            for _ in range(n_cols):
                empty_entry = nodes.entry()
                empty_entry += nodes.paragraph(text="")
                empty_row += empty_entry
            tbody += empty_row
            logger.info(f"[hermesbaby] Patched empty table: added row with {n_cols} columns.")

def _latex_protect_citations_in_captions(app, docname, source):
    """
    Convert citations inside captions to plain text to avoid LaTeX hyperlink issues.
    Transforms {cite:p}`ISO_25010` into [ISO_25010]

    This runs at source-read stage before MyST parsing, only for LaTeX builds.
    """
    if app.builder.format != 'latex':
        return

    import re

    # Pattern to match citations in various forms
    citation_pattern = re.compile(r'\{cite:[pts]+\}`([^`]+)`')

    def replace_citation(match):
        cite_key = match.group(1)
        return f'[{cite_key}]'

    # Modify the source in-place
    source[0] = citation_pattern.sub(replace_citation, source[0])


def _latex_download_and_convert_remote_images(app, doctree, docname):
    """
    Download remote images and convert unsupported formats (like .webp, .apng) to .png for LaTeX builds.
    """
    if app.builder.format != 'latex':
        return

    import hashlib
    from PIL import Image
    from io import BytesIO

    # Create a directory for converted images
    convert_dir = os.path.join(app.builder.outdir, '_converted_images')
    os.makedirs(convert_dir, exist_ok=True)

    for image_node in doctree.traverse(nodes.image):
        uri = image_node.get('uri', '')

        is_remote = uri.startswith('http://') or uri.startswith('https://')
        is_unsupported = uri.lower().endswith(('.apng', '.webp'))

        # Only process remote images or local unsupported formats
        if not (is_remote or is_unsupported):
            continue

        try:
            if is_remote:
                # Generate a unique filename based on URL hash
                url_hash = hashlib.md5(uri.encode()).hexdigest()
                local_filename = f"remote_{url_hash}.png"
                local_path = os.path.join(convert_dir, local_filename)

                # Download if not already cached
                if not os.path.exists(local_path):
                    logger.info(f"[hermesbaby] Downloading remote image: {uri}")
                    response = requests.get(uri, timeout=30, verify=False)
                    response.raise_for_status()

                    # Convert to PNG
                    img = Image.open(BytesIO(response.content))

                    # Convert RGBA to RGB if necessary
                    if img.mode in ('RGBA', 'LA', 'P'):
                        background = Image.new('RGB', img.size, (255, 255, 255))
                        if img.mode == 'P':
                            img = img.convert('RGBA')
                        background.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
                        img = background

                    # Save as PNG
                    img.save(local_path, 'PNG', optimize=True)
                    logger.info(f"[hermesbaby] Saved converted image to: {local_path}")

                # Convert to relative path for LaTeX (relative to output dir)
                # Use forward slashes for LaTeX compatibility on Windows
                rel_path = os.path.relpath(local_path, app.builder.outdir)
                image_node['uri'] = rel_path.replace('\\', '/')

            elif is_unsupported:
                # Handle local unsupported formats (.apng, .webp, etc.)
                # Resolve the path relative to source directory
                source_path = uri
                if not os.path.isabs(source_path):
                    source_path = os.path.join(app.srcdir, uri)

                if not os.path.exists(source_path):
                    logger.warning(f"[hermesbaby] Source image not found: {source_path}")
                    continue

                # Generate output filename
                base_name = os.path.splitext(os.path.basename(uri))[0]
                path_hash = hashlib.md5(uri.encode()).hexdigest()[:8]
                local_filename = f"{base_name}_{path_hash}.png"
                local_path = os.path.join(convert_dir, local_filename)

                # Convert if not already cached
                if not os.path.exists(local_path):
                    logger.info(f"[hermesbaby] Converting unsupported format: {uri}")
                    img = Image.open(source_path)

                    # Convert RGBA to RGB if necessary
                    if img.mode in ('RGBA', 'LA', 'P'):
                        background = Image.new('RGB', img.size, (255, 255, 255))
                        if img.mode == 'P':
                            img = img.convert('RGBA')
                        background.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
                        img = background

                    # Save as PNG
                    img.save(local_path, 'PNG', optimize=True)
                    logger.info(f"[hermesbaby] Converted to: {local_path}")

                # Convert to relative path for LaTeX (relative to output dir)
                # Use forward slashes for LaTeX compatibility on Windows
                rel_path = os.path.relpath(local_path, app.builder.outdir)
                image_node['uri'] = rel_path.replace('\\', '/')

        except Exception as e:
            logger.warning(f"[hermesbaby] Failed to process image {uri}: {e}")
            # Leave the original URI - it will fail but won't crash the build


def setup_app__latex_improve_tables(app):
    app.connect("doctree-read", _latex_patch_empty_body_tables)
    app.connect("source-read", _latex_protect_citations_in_captions)
    # Important: _latex_force_all_non_nested_tables_longtable must run BEFORE _latex_add_global_colspec
    # so that the longtable class is set before we generate the column spec
    # app.connect("doctree-resolved", _latex_force_all_non_nested_tables_longtable)
    # app.connect("doctree-resolved", _latex_add_global_colspec)
    app.connect("doctree-resolved", _latex_download_and_convert_remote_images)

if builder == "latex":
    app_setups.append(setup_app__latex_improve_tables)


# @see https://chatgpt.com/share/1ed3fcdf-0405-45a3-9fd6-fcb97d7e793c
def sanitize_filename(internal_string):
    # Normalize the string to decompose special characters (like umlauts)
    normalized_string = internal_string
    # normalized_string = unicodedata.normalize('NFKD', internal_string)

    # Encode the normalized string to ASCII bytes, ignoring non-ASCII characters
    ascii_bytes = normalized_string.encode("ascii", "ignore")

    # Decode the bytes back to a string
    ascii_string = ascii_bytes.decode("ascii")

    # Replace spaces and other undesirable characters with underscores
    safe_string = re.sub(r"[^\w\s-]", "", ascii_string).strip().lower()
    safe_string = re.sub(r"[-\s]+", "_", safe_string)

    return safe_string


_pdf_basename = sanitize_filename(config.syms["DOC__TITLE"].str_value)

# Make _pdf_basename available in html templates
html_context["_pdf_basename"] = _pdf_basename

# Grouping the document tree into LaTeX files. List of tuples
# (source start file, target name, title, author, documentclass [howto, manual, or own class]).

def handle_latex_special_chars(text: str) -> str:
    esc = {
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
        "\\": r"\textbackslash{}",
    }
    return "".join(esc.get(c, c) for c in text)


latex_documents = [
    (
        master_doc,
        f"{_pdf_basename}.tex",
        handle_latex_special_chars(config.syms["DOC__TITLE"].str_value),
        author,
        "manual",
    )
]

###############################################################################
### EXTENSIONS AND THEIR SETTINGS #############################################
###############################################################################
# Ordered list. Order: Most general first, then for more and more special usescases
# Just initialize as a list here. To be filled from extensions below
extensions = []

### Add additional files to output folder #####################################

# Here we can detect whether the build runs under sphinx-build or under sphinx-autobuild.
# This can be recognised by the presence of the environment variable "SPHINX_AUTOBUILD".

def _add_files_to_output_folder(app):
    additional_files_dir = os.path.join(_conf_realpath, "additional-files-for-out")

    # Set live to true in case value of environment variable "HERMESBABY_COMMAND" contains "live":
    live =  "live" in os.environ.get("HERMESBABY_COMMAND", "")

    # Copy favicon.ico
    src_file = os.path.join(additional_files_dir, "favicon.ico")
    dst_file = os.path.join(app.builder.outdir, "favicon.ico")
    shutil.copy2(src_file, dst_file)

    if live:
        if app.builder.name == 'latex':
            # Run index.html.jinja through jinja2 to create index.html
            src_file = os.path.join(additional_files_dir, "index.html.jinja")
            dst_file = os.path.join(app.builder.outdir, "index.html")
            import jinja2
            template_loader = jinja2.FileSystemLoader(searchpath=additional_files_dir)
            template_env = jinja2.Environment(loader=template_loader)
            template = template_env.get_template("index.html.jinja")
            rendered_content = template.render(
                title=config.syms["DOC__TITLE"].str_value,
                basename=_pdf_basename
            )
            with open(dst_file, "w", encoding="utf-8") as f_dst:
                f_dst.write(rendered_content)

            # Extract the pdfjs.zip to the output folder
            pdfjs_zip_file = os.path.join(additional_files_dir, "pdfjs.zip")
            shutil.unpack_archive(pdfjs_zip_file, app.builder.outdir)


def setup_app__add_files_to_output_folder(app):
    app.connect("builder-inited", _add_files_to_output_folder)

app_setups.append(setup_app__add_files_to_output_folder)


### Create redirects for moved pages ##########################################
# @see https://sphinxext-rediraffe.readthedocs.io

redirects_file = os.path.join(_src_realpath, "redirects.txt")

if os.path.exists(redirects_file):

    if os.getenv("HERMESBABY_PART_DIR"):
        logger.info("[hermesbaby] Skipping rediraffe extension in partial build.")

    else:

        extensions.append("sphinxext.rediraffe")

        rediraffe_redirects = str(redirects_file)
        rediraffe_branch = _git_branch


### Draw diagrams with "draw.io" ##############################################
# @see https://pypi.org/project/sphinxcontrib-drawio/

# Do use the local copy we made from sphinxcontrib-drawio version 0.0.17
#extensions.append("sphinxcontrib.drawio")
extensions.append("hermesbaby.drawio")

## Settings regarding run in headless mode

# Prevent from nasty console flickering
drawio_disable_verbose_electron = True

# Linux-only settings:
if "Linux" == platform.system():

    # Run virtual X-Server.
    drawio_headless = True
    drawio_headless_xvfb_restart_interval = 33

    # Make it work in dockerized CI environments
    drawio_no_sandbox = True
    drawio_disable_gpu = True
    drawio_disable_dev_shm_usage = True


## Settings regarding the output

drawio_default_export_scale = 100  # Default: 100
drawio_default_transparency = False  # Default: False
drawio_builder_export_format = (
    {  # dict ( builder: format (one out of: ["png", "jpg", "svg", "pdf"]) )
        "html": "svg",
        "latex": "pdf",
    }
)


### Make SVG images inline in HTML ##########################################
# @see https://github.com/satamame/sphinx-inline-svg
# @see https://crashedmind.github.io/PlantUMLHitchhikersGuide/


### Embed diagrams as code in plantuml language with "plantuml" ##############
# @see https://github.com/sphinx-contrib/plantuml
# User needs to explicitely enable it in the graphc with attribute `:class: inline-svg`

extensions.append("sphinx_inline_svg")

# Enabled for Myst as well by myst_enable_extensions.append("attrs_inline") in the Myst section in this config file


### Embedd diagrams as code in plantuml language with "plantuml" #############
# @see https://github.com/sphinx-contrib/plantuml
# @see https://crashedmind.github.io/PlantUMLHitchhikersGuide/

extensions.append("sphinxcontrib.plantuml")


## Settings regarding run in headless mode

_plantuml_config_file = "plantuml.config"


plantuml = f"java -jar {os.path.join(_tools_realpath, 'plantuml.jar')} -config {winning_config_realpath(_plantuml_config_file)}"


## Settings regarding the output

plantuml_batch_size = 500

# prefer using SVG for its scalability, therefore use this instead of just "svg":
plantuml_output_format = "svg_img"

plantuml_latex_output_format = "pdf"


### Author diagrams of arbitrary types with "Mermaid" #########################
# @see https://sphinxcontrib-mermaid-demo.readthedocs.io
# @see https://mermaid.js.org/syntax/gitgraph.html

extensions.append("sphinxcontrib.mermaid")

# Set the output format depending on builder:
# "raw" renders client-side in the browser (via mermaid.js), so no external
# "mmdc"/headless-browser tool is required for HTML builds. For the
# latex/PDF builder this is overwritten below with "pdf", since LaTeX cannot
# execute JavaScript and therefore needs a pre-rendered static image.

mermaid_output_format = "raw"


def setup_app__mermaid(app):
    app.connect("builder-inited", _mermaid_on_builder_inited)


app_setups.append(setup_app__mermaid)


def _mermaid_on_builder_inited(app):

    if "latex" == app.builder.name:
        # Override setting(s)
        app.config.mermaid_output_format = "pdf"


# This allows commands other than binary executables to be executed on Windows.
# Does work on Windows, only.
if "Windows" == platform.system():
    mermaid_cmd_shell = "True"

# For individual parameters, a list of parameters can be added. Refer to https://github.com/mermaidjs/mermaid.cli#options.
mermaid_params = []

# Make it work under Linux as root (in CI in docker container)
# Works on Windows with any user as well.
mermaid_params += ["-p", winning_config_realpath("puppeteer.config.json")]

# Styling
mermaid_params += ["--backgroundColor", "transparent"]
mermaid_params += ["--theme", "forest"]

# NOTE: "mermaid-cli" >= 11 renamed "--width"/"--height" to "--size" (a single
# maximum dimension). Use "--size" so PDF builds work with current
# "mermaid-cli" releases; this only affects the PDF/latex builder, since HTML
# renders client-side via "mermaid_output_format = raw" above.
mermaid_params += ["--size", "400"]

mermaid_d3_zoom = True


### Author diagrams of arbitrary types with "Graphviz" ########################
# @see https://www.sphinx-doc.org/en/master/usage/extensions/graphviz.html
# @see https://graphviz.org/gallery/
# @see https://graphviz.org/docs/attrs/rankdir/

if True:

    extensions.append("sphinx.ext.graphviz")

    # In case a pdf is generated, we use pdf as output format:
    if "latex" == builder:
        graphviz_output_format = "pdf"
    else:
        graphviz_output_format = "svg"


### Add copy-to-clipboard button to codeblocks ################################
# @see https://sphinx-copybutton.readthedocs.io

extensions.append("sphinx_copybutton")


### Manage document hierarchy from the filesystem #############################

if config.syms["DOC__TOCTREE_MODE_FILESYSTEM"].str_value == "y":
    extensions.append("sphinx_external_toc")
    use_multitoc_numbering = True
    _build_realpath = os.path.realpath(
        os.environ.get(
            "HERMESBABY_BUILD_DIR",
            os.path.join(
                _cwd_realpath,
                config.syms["BUILD__DIRS__BUILD"].str_value,
                os.environ.get("HERMESBABY_COMMAND", "html"),
                os.environ.get("HERMESBABY_LANGUAGE", ""),
            ),
        )
    )
    external_toc_path = os.path.join(_build_realpath, "_toc.yml")
    external_toc_exclude_missing = False

    def setup_app__drop_manual_toctrees(app):
        from hermesbaby.filesystem_toc import DropManualToctrees

        app.add_transform(DropManualToctrees)

    app_setups.append(setup_app__drop_manual_toctrees)


def setup_app__normalize_toctree_placement(app):
    from hermesbaby.toctree_placement import NormalizeToctreePlacement

    app.add_transform(NormalizeToctreePlacement)


if config.syms["DOC__TOCTREE_MODE_FILESYSTEM"].str_value == "y":
    app_setups.append(setup_app__normalize_toctree_placement)


### Manage todos with "todo" ##################################################
# @see https://www.sphinx-doc.org/en/master/usage/extensions/todo.html

extensions.append("sphinx.ext.todo")

todo_include_todos = True


### Enable Lists of Figures and Tables ########################################
# @see loflot/README.md

extensions.append("hermesbaby.loflot")


### Add sophistic html elements - use with care ###############################
# @see https://sphinx-design.readthedocs.io

extensions.append("sphinx_design")

tags_create_tags = False


### Add tagging ###############################################################
# @see https://sphinx-tags.readthedocs.io

extensions.append("sphinx_tags")

# Enable/disable the functionality
tags_create_tags = False

# Configuring the functionality
tags_create_badges = True
tags_page_header = "Tags"
tags_page_title = "Seiten getaggt mit"

tags_badge_colors = {
    "in_work": "warrning",
    "draft": "dark",
    "in_review": "primary",
    "approved": "success",
    "info": "info",
    "in_doubt": "danger",
}


### Include Markdown (*.md) sources, e.g. for tables  #########################
# @see https://sphinx-mdinclude.omnilib.dev

extensions.append("sphinx_mdinclude")


### Render tables from excel files (xlsx)  ####################################
# @see https://github.com/kkAyataka/sphinxcontrib-xlsxtable

extensions.append("sphinxcontrib.xlsxtable")


### Register additional lexers for code-block directives  #####################

# Register lexer for *.robot files
from robotframeworklexer import RobotFrameworkLexer
from sphinx.highlighting import lexers

lexers["robot"] = RobotFrameworkLexer()


# Register <next-lexer-to-come>

### Create sophisticated tables  ##############################################
# @see https://sharm294.github.io/sphinx-datatables/
# @see https://datatables.net/

extensions.append("sphinxcontrib.jquery")
extensions.append("sphinx_datatables")


### Enable bibliography in bibtex format ######################################
# @see https://sphinxcontrib-bibtex.readthedocs.io/
# @see https://www.bibtex.com/g/bibtex-format/

extensions.append("sphinxcontrib.bibtex")

bibtex_bibfiles = []

bibtex_bibfiles_candidates = [
    os.path.join(_src_realpath, "bibliography.bib"),
    os.path.join(_src_realpath, "bibliography/*.bib"),
]


def append_existing_files(file_list, patterns_to_check):
    from glob import glob
    for file_pattern in patterns_to_check:
        file_list += glob(file_pattern)
    if len(file_list)==0:
        logger.info(
            f"There is no {patterns_to_check}. You may create one to start a bibliography. See https://www.bibtex.com/g/bibtex-format/ for more information."
        )


append_existing_files(bibtex_bibfiles, bibtex_bibfiles_candidates)

#
# This section defines a custom style from references
#
# For techreports, online, and misc references the
# KeyLabelStyle allows to define a custom label using the
# 'label' or 'shorthand' field (any entry type), or for these types
# the 'key' field or the 'number' field
#
from pybtex.style.formatting.unsrt import Style as UnsrtStyle
from pybtex.style.labels.alpha import LabelStyle as AlphaLabelStyle

class KeyLabelStyle(AlphaLabelStyle):
    def format_label(self, entry):
        label = super(KeyLabelStyle, self).format_label(entry)
        for custom_field in ('label', 'shorthand'):
            custom_label = entry.fields.get(custom_field)
            if custom_label:
                return custom_label
        if (entry.type in ['techreport', 'online', 'misc']):
            label = entry.fields.get('key', entry.fields.get('number', label))
        return label

class CustomKeyStyle(UnsrtStyle):
    default_sorting_style = 'author_year_title'

    def __init__(self, *args, **kwargs):
        super(CustomKeyStyle, self).__init__(*args, **kwargs)
        self.label_style = KeyLabelStyle()
        self.format_labels = self.label_style.format_labels

from pybtex.plugin import register_plugin
register_plugin('pybtex.style.formatting', 'customkey', CustomKeyStyle)

bibtex_default_style = "customkey"  # unsorted or pick "ieee"/"plain"/"alpha", etc.


### Convert images for LaTeX/PDF builds  ###################################
# @see https://www.sphinx-doc.org/en/master/usage/extensions/imgconverter.html

if builder == 'latex':
    extensions.append("sphinx.ext.imgconverter")


### Create hyperlinks to issues  ##############################################
# @see https://www.sphinx-doc.org/en/master/usage/extensions/extlinks.html

extensions.append("sphinx.ext.extlinks")

extlinks = {
    "jira": (config.syms["LINK_PATTERNS__JIRA"].str_value, "%s"),
    "issue": (config.syms["LINK_PATTERNS__ISSUE"].str_value, "%s"),
    "repo": (config.syms["LINK_PATTERNS__REPO"].str_value, "%s"),
    "job": (config.syms["LINK_PATTERNS__JOB"].str_value, "%s"),
    "user": (config.syms["LINK_PATTERNS__USER"].str_value, "%s"),
}

extlinks_detect_hardcoded_links = False


### Create references to anchors in other documents with intersphinx ##########
# @see https://www.sphinx-doc.org/en/master/usage/extensions/intersphinx.html

_intersphinx_delayed_log_messages = []


def setup_app__intersphinx(app):
    logger = logging.getLogger(__name__)
    for message in _intersphinx_delayed_log_messages:
        level = message["level"]
        text = message["text"]

        if level == "info":
            logger.info(text)
        elif level == "warning":
            logger.warning(text)
        elif level == "error":
            logger.error(text)


def _create_intersphinx_mapping_from_yaml(some_yaml_heredoc, user, password):
    """
    Create intersphinx_mapping from a YAML heredoc.
    Adds validation, optional basic-auth injection, and reachability probing
    (HEAD request for objects.inv) while deferring log output via
    _intersphinx_delayed_log_messages.
    YAML format:
      specifications:
        - identifier: <name>
          url: https://host/path
          options: {}            # optional
    """
    REF_INDEX_FILE = "objects.inv"

    # Normalize possibly tuple-wrapped credentials (current config captures as single-item tuples)
    if isinstance(user, (tuple, list)):
        user = user[0] if user else None
    if isinstance(password, (tuple, list)):
        password = password[0] if password else None

    if not some_yaml_heredoc or not some_yaml_heredoc.strip():
        _intersphinx_delayed_log_messages.append(
            dict(
                level="warning",
                text="Empty YAML provided for intersphinx configuration. 'intersphinx' stays disabled.",
            )
        )
        return None

    try:
        config_data = yaml.safe_load(some_yaml_heredoc)
    except yaml.YAMLError as e:
        _intersphinx_delayed_log_messages.append(
            dict(level="error", text=f"Error parsing intersphinx YAML: {e}")
        )
        return None

    if not isinstance(config_data, dict):
        _intersphinx_delayed_log_messages.append(
            dict(
                level="error",
                text="Parsed intersphinx YAML root is not a mapping. Aborting.",
            )
        )
        return None

    specs = config_data.get("specifications", [])
    if not isinstance(specs, list):
        _intersphinx_delayed_log_messages.append(
            dict(
                level="error",
                text="Key 'specifications' must contain a list. Aborting.",
            )
        )
        return None

    intersphinx_mapping = {}
    added = 0
    skipped = 0

    for idx, spec in enumerate(specs):
        if not isinstance(spec, dict):
            _intersphinx_delayed_log_messages.append(
                dict(
                    level="warning",
                    text=f"Specification #{idx} is not a mapping. Skipped.",
                )
            )
            skipped += 1
            continue

        identifier = spec.get("identifier")
        url = spec.get("url")
        options = spec.get("options", {})

        if not identifier:
            _intersphinx_delayed_log_messages.append(
                dict(
                    level="warning",
                    text=f"Specification #{idx} missing 'identifier'. Skipped.",
                )
            )
            skipped += 1
            continue
        if not url:
            _intersphinx_delayed_log_messages.append(
                dict(
                    level="warning",
                    text=f"Specification '{identifier}' missing 'url'. Skipped.",
                )
            )
            skipped += 1
            continue

        # Inject credentials
        if user and password:
            url = url.replace("://", f"://{user}:{password}@")

        intersphinx_mapping[identifier] = (url, options)
        added += 1

    if added == 0:
        _intersphinx_delayed_log_messages.append(
            dict(
                level="warning",
                text="No valid intersphinx specifications found. 'intersphinx' stays disabled.",
            )
        )
        return None

    _intersphinx_delayed_log_messages.append(
        dict(
            level="info",
            text=f"Prepared {added} intersphinx mapping(s), skipped {skipped} invalid specification(s).",
        )
    )

    # Probe availability of objects.inv
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    for identifier, (url_with_auth, _opts) in intersphinx_mapping.items():
        # Remove injected credentials for display
        display_url = re.sub(r"://[^@]+@", "://", url_with_auth)
        test_url = f"{url_with_auth.rstrip('/')}/{REF_INDEX_FILE}"
        try:
            response = requests.head(test_url, verify=False, timeout=5)
            if response.status_code == 200:
                _intersphinx_delayed_log_messages.append(
                    dict(
                        level="info",
                        text=f"[intersphinx:{identifier}] Found cross-reference index at {display_url}",
                    )
                )
            else:
                _intersphinx_delayed_log_messages.append(
                    dict(
                        level="warning",
                        text=f"[intersphinx:{identifier}] No '{REF_INDEX_FILE}' at {display_url} (HTTP {response.status_code}).",
                    )
                )
        except requests.exceptions.RequestException as e:
            _intersphinx_delayed_log_messages.append(
                dict(
                    level="error",
                    text=f"[intersphinx:{identifier}] Error probing {display_url}: {e}",
                )
            )
            # continue probing others; keep existing entries

    return intersphinx_mapping


def _intersphinx__workaround_corporate_ssl_certificates():
    import ssl

    from sphinx.ext.intersphinx import fetch_inventory

    def patched_fetch_inventory(app, uri, inv):
        try:
            return fetch_inventory(app, uri, inv, ssl._create_unverified_context())
        except Exception as e:
            app.warn(f"Failed to fetch inventory from {uri}: {e}")
            return {}


intersphinx_mapping = None

_intersphinx_config_path = os.path.join(_src_realpath, "cross-doc-ref.config.yaml")
_intersphinx_user = (config.syms["PUBLISH__CROSS_REFERENCES__USER"].str_value,) or None
_intersphinx_password = (
    config.syms["PUBLISH__CROSS_REFERENCES__PASSWORD"].str_value,
) or None

_intersphinx_config_as_yaml = None
if os.path.exists(_intersphinx_config_path):
    with open(_intersphinx_config_path, "r") as f:
        _intersphinx_config_as_yaml = f.read()

if _intersphinx_config_as_yaml:

    extensions.append("sphinx.ext.intersphinx")

    _intersphinx__workaround_corporate_ssl_certificates()

    intersphinx_mapping = _create_intersphinx_mapping_from_yaml(
        _intersphinx_config_as_yaml, _intersphinx_user, _intersphinx_password
    )

    app_setups.append(setup_app__intersphinx)


logger.info(f"intersphinx_mapping: {intersphinx_mapping}")


### Link documentation items with "mlx.traceability" ##########################
# @see https://melexis.github.io/sphinx-traceability-extension

extensions.append("mlx.traceability")

import mlx.traceability

html_static_path.append(
    os.path.join(os.path.dirname(mlx.traceability.__file__), "assets")
)

traceability_relationships = {
    "jira": "",
}

traceability_relationship_to_string = {
    "jira": "JIRA item",
}

traceability_external_relationship_to_url = {
    "jira": "https://jira.yourcompany.com/browse/field1",
}

traceability_render_relationship_per_item = True


### Render reST from data in any format using Jinja2 templating engine ######
# @see https://jinja.palletsprojects.com/templates
# @see https://sphinxcontribdatatemplates.readthedocs.io/en/latest/index.html

extensions.append("sphinxcontrib.datatemplates")


def _append_all_datatemplates_paths(root_dir: str) -> None:
    """Find all folders named 'datatemplates' under root_dir and add them to templates_path."""
    exclude_patterns_norm = [p.replace("\\", "/") for p in exclude_patterns]

    def _is_excluded_dir(rel_dir_posix: str) -> bool:
        # exclude_patterns is a file/path glob list. To decide whether a directory is excluded,
        # probe a synthetic child path; patterns like "foo/**" or "**/foo/**/*" then match.
        probe = f"{rel_dir_posix}/__hb_probe__" if rel_dir_posix not in {"", "."} else "__hb_probe__"
        return any(fnmatch.fnmatch(probe, pattern) for pattern in exclude_patterns_norm)

    # Resolve existing template paths (support relative and absolute entries)
    existing_realpaths = set()
    for template_path in templates_path:
        if os.path.isabs(template_path):
            existing_realpaths.add(os.path.realpath(template_path))
        else:
            existing_realpaths.add(os.path.realpath(os.path.join(_conf_realpath, template_path)))

    found = []
    for dirpath, dirnames, _filenames in os.walk(root_dir, topdown=True, followlinks=False):
        # Prune traversal using the same globs as Sphinx's exclude_patterns.
        pruned = []
        for dirname in dirnames:
            candidate = os.path.join(dirpath, dirname)
            rel_dir = os.path.relpath(candidate, root_dir).replace("\\", "/")
            if not _is_excluded_dir(rel_dir):
                pruned.append(dirname)
        dirnames[:] = pruned

        if os.path.basename(dirpath) != "datatemplates":
            continue

        realpath = os.path.realpath(dirpath)
        if realpath in existing_realpaths:
            continue

        found.append(dirpath)
        existing_realpaths.add(realpath)

    for dirpath in sorted(found):
        templates_path.append(dirpath)

    logger.info(
        f"[hermesbaby] datatemplates discovery: added {len(found)} folder(s) under {root_dir}"
    )


_append_all_datatemplates_paths(_src_realpath)


import html

from bs4 import BeautifulSoup


def html_to_rst(html_content):
    """
    Converts HTML content to reStructuredText (reST).

    Args:
    html_content (str): The HTML content to convert.

    Returns:
    str: The converted reST content.
    """
    # Unescape HTML entities
    unescaped_content = html.unescape(html_content)

    # Parse HTML content
    soup = BeautifulSoup(unescaped_content, "html.parser")

    # Convert HTML to reST
    rst_content = convert_tags_to_rst(soup)

    # Remove subsequent empty lines from the text
    rst_content = re.sub(r"\n\s*\n+", "\n\n", rst_content)

    # Apply intendation
    indent_spaces = 4
    indent = " " * indent_spaces
    indented_lines = [
        (indent + line if line.strip() else line) for line in rst_content.split("\n")
    ]
    rst_content = "\n".join(indented_lines)

    return rst_content


def convert_tags_to_rst(element):
    """
    Recursively converts HTML tags to reST.

    Args:
    element (BeautifulSoup element): Parsed HTML element.

    Returns:
    str: The converted reST content.
    """
    if element.name is None:
        return str(element)

    rst_content = ""
    if element.name == "b" or element.name == "strong":
        rst_content += f"**{element.get_text()}**"
    elif element.name == "i" or element.name == "em":
        rst_content += f"*{element.get_text()}*"
    elif element.name == "a":
        href = element.get("href", "")
        text = element.get_text()
        rst_content += f"`{text} <{href}>`_"
    elif element.name == "p":
        rst_content += f"\n\n{element.get_text()}\n\n"
    elif element.name == "br":
        rst_content += "\n"
    elif element.name == "h1":
        text = element.get_text()
        rst_content += f"\n\n{text}\n{'=' * len(text)}\n\n"
    elif element.name == "h2":
        text = element.get_text()
        rst_content += f"\n\n{text}\n{'-' * len(text)}\n\n"
    elif element.name == "ul":
        rst_content += "\n\n" + "".join(
            [
                f"* {convert_tags_to_rst(li)}\n"
                for li in element.find_all("li", recursive=False)
            ]
        )
    elif element.name == "ol":
        rst_content += "\n\n" + "".join(
            [
                f"#. {convert_tags_to_rst(li)}\n"
                for li in element.find_all("li", recursive=False)
            ]
        )
    else:
        # Handle other tags or nested content
        for child in element.children:
            rst_content += convert_tags_to_rst(child)

    return rst_content


def setup_app__datatemplates(app):
    app.connect("builder-inited", _datatemplates_on_builder_inited)


app_setups.append(setup_app__datatemplates)


def _datatemplates_on_builder_inited(app):

    if app.builder.name == "dirhtml" or app.builder.name == "html":
        # Access the Jinja2 environment
        env = app.builder.templates.environment

        # Register the custom filter
        env.filters["html_to_rst"] = html_to_rst


### Add Jupyter notebooks to the toctree ######################################
# @see https://myst-nb.readthedocs.io/en/latest/configuration.html
# @see https://docs.readthedocs.io/en/stable/guides/jupyter.html

extensions.append("myst_nb")

# Timeout for notebooks, default of 30 seconds
nb_execution_timeout = 60


### Add other markdown formats other than .rst  ##############################
# @see https://www.sphinx-doc.org/en/master/usage/markdown.html
# @see https://myst-parser.readthedocs.io/en/latest/sphinx/intro.html
# @see https://myst-parser.readthedocs.io/en/latest/index.html
# @see https://myst-parser.readthedocs.io/en/latest/configuration.html


# Avoid clash with myst_nb (below). myst_nb automatically activates myst_parser.
# So if extensions already contains "myst_nb", we do not add "myst_parser" again.
if "myst_nb" not in extensions:
    extensions.append("myst_parser")

myst_enable_extensions = [
    "amsmath",
    "attrs_inline",
    "colon_fence",
    "deflist",
    "dollarmath",
    "fieldlist",
    "html_admonition",
    "html_image",
    "linkify",
    "replacements",
    # "smartquotes",
    "strikethrough",
    "substitution",
    "tasklist",
]

# Render fenced ```drawio blocks (VS Code Draw.io Integration) as diagrams.
# Preserve entries possibly configured earlier.
myst_fence_as_directive = list(globals().get("myst_fence_as_directive", []))
if "drawio" not in myst_fence_as_directive:
    myst_fence_as_directive.append("drawio")

smartquotes = False  #  Prevent (c) → ©, etc.


### Support GitHub Flavored Markdown (GFM) alongside MyST #####################
# @see https://github.github.com/gfm/
# @see https://docs.github.com/en/get-started/writing-on-github
#
# Extends the MyST/myst-nb pipeline configured above so that Markdown
# authored for GitHub.com (GFM plus the most common GitHub.com rendering
# extensions, e.g. ```mermaid``` fences and ``> [!NOTE]`` alerts) renders
# correctly, without maintaining two versions of the same document.
# This does not replace or restrict MyST parsing in any way.

extensions.append("hermesbaby.github_markdown")

# GFM strikethrough is rendered as raw ``<s>`` HTML (there is no equivalent
# docutils node); MyST warns about this on every use, as a reminder that it
# has no LaTeX/PDF equivalent. HermesBaby already documents that limitation,
# so the (non-actionable) warning is suppressed to keep `-W` builds clean.
suppress_warnings.append("myst.strikethrough")

myst_substitutions = {}

myst_substitutions_from_config = {
    f"CONFIG_{key}": symbol.str_value
    for key, symbol in config.syms.items()
    if symbol.visibility
}

# Here we merge myst_substitutions_from_config into myst_substitutions.
# In case of conflict, myst_substitutions_from_config has higher precedence.
for key, value in myst_substitutions_from_config.items():
    if key not in myst_substitutions:
        myst_substitutions[key] = value
    else:
        myst_substitutions[key] = myst_substitutions_from_config[key]


substitutions_realpath_user = os.path.join(_src_realpath, "substitutions.yaml")

# In case `substitutions_realpath_user` exists, then it is read in to the dict myst_substitutions_from_file
if os.path.exists(substitutions_realpath_user):
    logger.info(f"Loading substitutions from {substitutions_realpath_user}")
    try:
        with open(substitutions_realpath_user, "r", encoding="utf-8") as file:
            substitutions_from_file = yaml.safe_load(file)
            if substitutions_from_file:
                for key, value in substitutions_from_file.items():
                    if key not in myst_substitutions:
                        myst_substitutions[key] = value
                    else:
                        myst_substitutions[key] = substitutions_from_file[key]
    except Exception as e:
        logger.error(
            f"Error loading substitutions from {substitutions_realpath_user}: {e}"
        )
else:
    logger.info(
        f"There is no '{substitutions_realpath_user}'. You may create one to define substitutions with Jinja statements."
    )

###############################################################################
### BEGIN OF SPHINX-TOOLBOX EXTENSION #########################################
###############################################################################
# @see https://sphinx-toolbox.readthedocs.io

### Add configuration values ##################################################
# @see https://sphinx-toolbox.readthedocs.io/en/latest/extensions/confval.html

extensions.append("sphinx_toolbox.confval")


### Add next toolbox extension here ###########################################
# @see


###############################################################################
### END OF SPHINX-TOOLBOX EXTENSION ###########################################
###############################################################################


###############################################################################
### BEGIN OF COMPUTATIONAL NARRATIVE WITH JUPYTER #############################
###############################################################################

### Embed python code and its results #########################################
# @see https://jupyter-sphinx.readthedocs.io
# @see https://blog.jupyter.org/integrating-output-in-documentation-with-jupyter-sphinx-ecf569ddab85

extensions.append("jupyter_sphinx")


###############################################################################
### END OF COMPUTATIONAL NARRATIVE WITH JUPYTER ###############################
###############################################################################

###############################################################################
### BEGIN OF EXTENSIONS UNDER EARLY DEVELOPMENT ###############################
###############################################################################

_extensions_under_development_path = os.path.join(_conf_realpath, "..")
sys.path.append(_extensions_under_development_path)

### Tag sections, paragraphs, figures, ... anything ###########################
# @see ../sphinx-contrib/pre-post-build/README.md


extensions.append("hermesbaby.pre-post-build")

pre_post_build_programs = {
    "post": [
        {
            "name": "Create PDF from Latex code",
            "builder": "latex",
            "condition": "on_success",
            "program": "latexmk",
            "args": [
                "-pdf",
                "-pdflatex=lualatex",
                "-halt-on-error",
                "-file-line-error",
                "-interaction=nonstopmode",
                "-latexoption=-interaction=nonstopmode",
                "-latexoption=-halt-on-error",
                "-latexoption=-file-line-error",
                f"{_pdf_basename}.tex",
            ],
            "cwd": "$outputdir",
            "severity": "error",
            "output": "on_error",
        }
    ]
}


### Conditional toctree entries with toctree-only #############################
# @see ../sphinx-contrib/toctree-only/README.md

extensions.append("hermesbaby.toctree-only")


## By applying Jinja2 Templating Engine every rst file ########################

# @see https://ericholscher.com/blog/2016/jul/25/integrating-jinja-rst-sphinx/
# @see https://stackoverflow.com/questions/54520956/declare-additional-dependency-to-sphinx-build-in-an-extension
# @see https://www.sphinx-doc.org/en/master/extdev/appapi.html
# @see https://www.sphinx-doc.org/en/master/extdev/appapi.html#sphinx.application.Sphinx.add_config_value
# @see https://jinja.palletsprojects.com/en/3.0.x/api/


config_as_dict = {
    key: symbol.str_value for key, symbol in config.syms.items() if symbol.visibility
}


def rstjinja(app, docname, source):
    """
    Render our pages as a jinja template for fancy templating goodness.
    """
    src = source[0]
    try:
        rendered = app.builder.templates.render_string(src, app.config.config_as_dict)
    except:
        print("ERROR in Jinja template while processing " + docname)

    source[0] = rendered


def setup_app__rstjinja(app):
    app.add_config_value(name="config_as_dict", default={}, rebuild=True)
    app.connect("source-read", rstjinja)


if False:
    app_setups.append(setup_app__rstjinja)

###############################################################################
### END OF EXTENSIONS UNDER EARLY DEVELOPMENT #################################
###############################################################################


###############################################################################
### Extend by user-defined project's conf.py ##################################
###############################################################################


def _ensure_requirements(requirements_file):
    if not os.path.isfile(requirements_file):
        # No requirements file, nothing to do
        return
    from importlib.metadata import PackageNotFoundError, version
    from importlib.util import find_spec
    from packaging.requirements import Requirement
    from packaging.version import Version

    with open(requirements_file) as f:
        required = [
            line.strip() for line in f if line.strip() and not line.startswith("#")
        ]
    if not required:
        # Empty requirements.txt
        return

    for requirement_text in required:
        requirement = Requirement(requirement_text)
        if requirement.marker and not requirement.marker.evaluate():
            continue
        try:
            installed_version = Version(version(requirement.name))
        except PackageNotFoundError:
            break
        if installed_version not in requirement.specifier:
            break
    else:
        return

    logger.info(f"[hermesbaby] Installing requirements from {requirements_file} ...")
    if find_spec("pip") is None:
        subprocess.check_call([sys.executable, "-m", "ensurepip"])
    subprocess.check_call(
        [sys.executable, "-m", "pip", "install", "-r", requirements_file]
    )
    logger.info("[hermesbaby] Relaunching build process...")
    os.chdir(_cwd_realpath)
    os.execv(sys.executable, [sys.executable] + sys.argv)


_user_conf_path = os.path.join(_config_realpath, "conf.py")
if os.path.exists(_user_conf_path):
    logger.info(
        f"Using project config file {_user_conf_path}. If you like, tell me what great things you have done there within a new ticket at https://github.com/hermesbaby/hermesbaby/issues ."
    )
else:
    logger.info(
        f"There is no '{_user_conf_path}', You may place a custom conf.py there to extend your docs-as-code environment."
    )
    _user_conf_path = None

# Bootstrap dependencies
if _user_conf_path:
    _user_requirements_path = os.path.join(_config_realpath, "requirements.txt")
    if os.path.exists(_user_requirements_path):
        logger.info(f"Using project requirements file {_user_requirements_path}")
        _ensure_requirements(_user_requirements_path)
    else:
        logger.info(
            f"There is no '{_user_requirements_path}'. You may place a custom requirements.txt there to install additional dependencies."
        )


class MockApp:
    def __init__(self):
        self._calls = []

    def __getattr__(self, name):
        def recorder(*args, **kwargs):
            self._calls.append((name, args, kwargs))

        return recorder


_mock_app = MockApp()

_mock_extentions = []

_hermesbaby_extention_api = {
    "extensions": _mock_extentions,
    "roles": roles,
    "nodes": nodes,
    "app": _mock_app,
}

if _user_conf_path:

    # Integrate the user-provided conf.py file and inject the api
    user_ns = runpy.run_path(_user_conf_path, init_globals=_hermesbaby_extention_api)

    # Back-inject
    for key in _hermesbaby_extention_api:
        _hermesbaby_extention_api[key] = user_ns[key]

    # Insert the user-defined extensions into the list of extensions
    for ext in _mock_extentions:
        if ext not in extensions:
            extensions.append(ext)


if "sphinx_needs" in extensions:
    needs_id_required = False
    needs_id_regex = "^[a-zA-Z0-9_]{5,}"
    needs_title_optional = True
    needs_types = [
        dict(
            directive="uc",
            title="UseCase",
            prefix="uc_",
            color="#FFFFFF",
            style="usecase",
        ),
        dict(
            directive="block",
            title="Block",
            prefix="block_",
            color="#FFFFFF",
            style="rectangle",
        ),
        dict(
            directive="con",
            title="Connection",
            prefix="con_",
            color="#FFFFFF",
            style="queue",
        ),
        dict(
            directive="comp",
            title="Component",
            prefix="comp_",
            color="#FFFFFF",
            style="component",
        ),
        dict(
            directive="if",
            title="Interface",
            prefix="if_",
            color="#FFFFFF",
            style="interface",
        ),
        dict(
            directive="constraint",
            title="Constraint",
            prefix="constraint_",
            color="#FFFFFF",
            style="boundary",
        ),
        dict(
            directive="decision",
            title="Decision",
            prefix="decision_",
            color="#FFFFFF",
            style="hexagon",
        ),
        dict(
            directive="concept",
            title="Concept",
            prefix="concept_",
            color="#FFFFFF",
            style="cloud",
        ),
        dict(
            directive="spec",
            title="Specification",
            prefix="spec_",
            color="#FFFFFF",
            style="artifact",
        ),
        dict(
            directive="req",
            title="Requirement",
            prefix="req_",
            color="#FFFFFF",
            style="artifact",
        ),
    ]
    needs_role_need_template = "{title:*^20s}"


### Support partly builds #####################################################
# @see src/hermesbaby/partly/README.md

# Activate in case the command line option --extract is used.
# This is indicated that environment variable HERMESBABY_PART_DIR is set

if os.getenv("HERMESBABY_PART_DIR"):
    extensions.append("hermesbaby.partly")


###############################################################################
### Call all the above collected app setups functions #########################
###############################################################################


def setup(app):
    for app_setup in app_setups:
        app_setup(app)

    # Replay all calls (connect, add_config_value, etc.)
    for method, args, kwargs in _mock_app._calls:
        getattr(app, method)(*args, **kwargs)


### EOF #######################################################################
