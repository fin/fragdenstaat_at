import os
import re

# from datetime import timedelta
from pathlib import Path

from django.utils.translation import gettext_lazy as _

from configurations import values

from froide.settings import Base, German


def rec(x):
    return re.compile(x, re.I | re.U | re.M)


def env(key, default=None):
    return os.environ.get(key, default)


THEME_ROOT = Path(__file__).resolve().parent.parent


def es_hosts(value):
    """Normalise Elasticsearch host settings to scheme-qualified URLs.

    elasticsearch-py 8 rejects a bare ``host:port`` with
    ``ValueError: URL must include a 'scheme', 'host', and 'port' component``.
    Existing deployments and devcontainers set ``DJANGO_ELASTICSEARCH_HOSTS``
    without a scheme, so default to http:// rather than requiring every
    environment to be updated in lockstep.
    """
    hosts = [h.strip() for h in str(value).split(",") if h.strip()]
    return [h if "://" in h else "http://" + h for h in hosts]


class FragDenStaatBase(German, Base):
    ROOT_URLCONF = "fragdenstaat_at.theme.urls"
    ASGI_APPLICATION = "fragdenstaat_at.routing.application"

    LANGUAGES = (
        ("de-at", _("Austrian")),
        # ('de', _('German')),
    )
    USER_LANGUAGES = LANGUAGES
    LANGUAGE_CODE = "de-at"

    # Region for parsing fax numbers given in national format ("01 4000 81510").
    # froide_fax falls back to LANGUAGE_CODE's region subtag, which is AT here,
    # but state it outright: the fallback is one line of subtag parsing between
    # an Austrian number and being rejected as unusable.
    FAX_NUMBER_REGION = "AT"
    TESSERACT_LANGUAGE = "de"
    EASYLANG_ENABLED = False

    @property
    def INSTALLED_APPS(self):
        installed = super(FragDenStaatBase, self).INSTALLED_APPS
        installed.default = (
            # django-cms 5.1 dropped its hard dependency on an admin-style
            # package; without one, djangocms-attributes-field's key/value
            # widget (root_attributes / container_attributes on the Design
            # Container plugin) renders its "add pair" control as a 0x0
            # element. djangocms_simple_admin_style (the django-cms[admin-style]
            # extra) gives it a size again. It must precede django.contrib.admin
            # (pulled in via froide's INSTALLED_APPS) so its base_site.html wins.
            ["fragdenstaat_at.theme", "djangocms_simple_admin_style"]
            + installed.default
            + [
                "django.contrib.postgres",
                "djangocms_versioning",
                "cms",
                "djangocms_alias",
                "menus",
                "sekizai",
                # Export/import plugin trees as JSON (toolbar: Page > Export /
                # Import), for moving CMS content between environments. Stateless
                # -- no models, no migrations. Note it serialises plugin FKs as
                # raw pks, so a subtree referencing filer images, pages, public
                # bodies or datashow datasets needs those references re-checked
                # after an import into a different database.
                "djangocms_transfer",
                # easy thumbnails comes from froide
                "easy_thumbnails.optimize",
                "filer",
                # "mptt",
                "logentry_admin",
                "localflavor",
                # "fragdenstaat_at.fds_blog",
                "adminsortable2",
                # Customisations
                # Required by fds_newsletter/fds_mailing (D3): their flow
                # actions register against flowcontrol's model registry.
                "flowcontrol",
                # Required by fds_cms: its DatashowTable plugin models a
                # datashow.Dataset FK, and its video/embed plugins gate on a
                # cookie_consent.CookieGroup.
                "datashow",
                "cookie_consent",
                "fragdenstaat_at.fds_newsletter.apps.NewsletterConfig",
                "fragdenstaat_at.fds_cms.apps.FdsCmsConfig",
                "fragdenstaat_at.fds_cms_at.apps.FdsCmsAtConfig",
                "fragdenstaat_at.fds_donation.apps.FdsDonationConfig",
                "fragdenstaat_at.fds_mailing.apps.FdsMailingConfig",
                "fragdenstaat_at.fds_ogimage.apps.FdsOgImageConfig",
                # "fragdenstaat_at.fds_fximport.apps.FdsFxImportConfig",
                # Additional CMS plugins
                "djangocms_text",
                "djangocms_text.contrib.text_ckeditor4",
                "djangocms_picture",
                "djangocms_video",
                "djangocms_icon",
                "djangocms_link",
                "djangocms_frontend",
                "djangocms_frontend.contrib.accordion",
                "djangocms_frontend.contrib.alert",
                "djangocms_frontend.contrib.badge",
                "djangocms_frontend.contrib.card",
                "djangocms_frontend.contrib.carousel",
                "djangocms_frontend.contrib.collapse",
                "djangocms_frontend.contrib.content",
                "djangocms_frontend.contrib.grid",
                # Provides the `icon_tags` templatetag library that the link and
                # navigation components load; without it any djangocms_frontend
                # plugin that renders an icon raises TemplateSyntaxError. Icon is
                # a proxy model, so enabling it adds no table.
                "djangocms_frontend.contrib.icon",
                # Installed for its migration, not its plugin. contrib.carousel
                # imports ..image.models, which defines the Image proxy model;
                # without this app Django files it under djangocms_frontend,
                # which has no migration for it, so makemigrations keeps
                # proposing one. A proxy, so no table. The ImagePlugin itself is
                # unregistered in fds_cms/apps.py: we use djangocms_picture.
                "djangocms_frontend.contrib.image",
                "djangocms_frontend.contrib.jumbotron",
                "djangocms_frontend.contrib.link",
                "djangocms_frontend.contrib.listgroup",
                "djangocms_frontend.contrib.media",
                "djangocms_frontend.contrib.tabs",
                "djangocms_frontend.contrib.utilities",
                # Additional CMS plugins
                "sortabletable",
                "contractor",
                "djcelery_email",
                "django.contrib.redirects",
                # "django_prices",
                # "froide_campaign.apps.FroideCampaignConfig",
                # "froide_legalaction.apps.FroideLegalActionConfig",
                "froide_payment.apps.FroidePaymentConfig",
                # "froide_crowdfunding.apps.FroideCrowdfundingConfig",
                # "froide_food.apps.FroideFoodConfig",
                # "django_amenities.apps.AmenitiesConfig",
                "froide_fax.apps.FroideFaxConfig",
                # "froide_exam",
                # "froide_govplan.apps.FroideGovPlanConfig",
                # "legal_advice_builder.apps.LegalAdviceBuilderConfig",
                "fcdocs_annotate.annotation.apps.AnnotationConfig",
                "tinymce",
            ]
        )
        return installed.default

    STORAGES = {
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
        },
        "overwrite": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {"allow_overwrite": True},
        },
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }

    @property
    def TEMPLATES(self):
        TEMP = super().TEMPLATES
        if "DIRS" not in TEMP[0]:
            TEMP[0]["DIRS"] = []
        TEMP[0]["DIRS"] = [
            THEME_ROOT / "templates",
        ] + list(TEMP[0]["DIRS"])
        cps = TEMP[0]["OPTIONS"]["context_processors"]
        cps.extend(
            [
                "sekizai.context_processors.sekizai",
                "cms.context_processors.cms_settings",
                "fragdenstaat_at.theme.context_processors.theme_settings",
            ]
        )

        return TEMP

    @property
    def LOCALE_PATHS(self):
        locales = list(super().LOCALE_PATHS)
        return [
            os.path.join(THEME_ROOT, "locale"),
        ] + locales

    STATIC_ROOT = values.Value(THEME_ROOT.parent / "public")
    FRONTEND_BUILD_DIR = THEME_ROOT.parent / "build"

    @property
    def STATICFILES_DIRS(self):
        return [THEME_ROOT / "static"] + list(super().STATICFILES_DIRS)

    # def three_days_ago_but_not_sundays(date):
    #     """
    #     return tuple of gte and lt dates
    #     """
    #     weekday = date.weekday()
    #     if weekday == 6:
    #         # empty filter on Sunday
    #         return (date, date)
    #     elif weekday == 5:
    #         # on Saturday, send Wednesday and Thursday subscribers
    #         return (date - timedelta(days=3), date - timedelta(days=1))
    #     # Otherwise send three days ago subscribers
    #     return (date - timedelta(days=3), date - timedelta(days=2))

    # NEWSLETTER_WELCOME_MAILINTENT = {DEFAULT_NEWSLETTER: "fds_newsletter/email/welcome"}
    # NEWSLETTER_ONBOARDING_SCHEDULE = [
    #     {
    #         "newsletter": DEFAULT_NEWSLETTER,
    #         "mail_intent": "fds_newsletter/email/intro",
    #         "date": three_days_ago_but_not_sundays,
    #     }
    # ]

    # Newsletter
    # Newsletter slugs are nominal under D3: nothing subscribes anyone, because
    # every donation form sets hide_contact=True and the ?newsletter bypass is
    # neutralised. Kept at DE's values to minimise divergence.
    DEFAULT_NEWSLETTER = "fragdenstaat"
    DONOR_NEWSLETTER = "spenden"
    NEWSLETTER_PIXEL_ORIGIN = env("NEWSLETTER_PIXEL_ORIGIN", "http://localhost:8000")
    NEWSLETTER_PIXEL_LOG = env("NEWSLETTER_PIXEL_LOG", "/var/log/pixel.log")

    # BLOG

    ARTICLE_CONTENT_TEMPLATES = []
    ARTICLE_DETAIL_TEMPLATES = []

    PARLER_LANGUAGES = {
        1: ({"code": "de-at"},),
        # 2: (
        #    {'code': 'de'},
        # ),
        "default": {
            # the default; let .active_translations() return fallbacks too.
            "hide_untranslated": False,
        },
    }

    # CMS
    CMS_PERMISSION = True
    CMS_RAW_ID_USERS = 50
    CMS_CONFIRM_VERSION4 = True
    CMS_MIGRATION_USER_ID = 1
    VERSIONING_ALIAS_MODELS_ENABLED = True

    CMS_LANGUAGES = {
        # Customize this
        "default": {
            "public": True,
            "hide_untranslated": False,
            # "hide_untranslated": True,
            "redirect_on_fallback": False,
            # "fallbacks": [],
        },
        1: [
            {
                "public": True,
                "code": "de-at",
                "hide_untranslated": False,
                "name": _("Austrian"),
                "redirect_on_fallback": False,
                # "fallbacks": ["de"],
            }
        ],
        # 2: [
        #    {
        #        'public': True,
        #        'code': 'de',
        #        'hide_untranslated': False,
        #        'name': _('German'),
        #        'redirect_on_fallback': False,
        #        'fallbacks': ['de-at'],
        #    }
        # ],
    }

    CMS_SIDEFRAME_ENABLED = False
    CMS_TOOLBAR_ANONYMOUS_ON = False
    CMS_TEMPLATES = [
        ("cms/home.html", "Homepage template"),
        ("cms/page.html", "Page template"),
        ("cms/page_headerless.html", "Page without header"),
        ("cms/page_reduced.html", "Page reduced"),
        ("cms/page_minimal.html", "Page minimal"),
        ("cms/page_breadcrumb.html", "Page with breadcrumbs"),
        ("cms/blog_base.html", "Blog base template"),
        ("cms/help_base.html", "Help base template"),
        ("cms/pub_base.html", "Book Publication template"),
        # ("froide_govplan/base.html", "Govplan base template"),
        ("cms/page_anon.html", "Page without tracking"),
        # ("cmssites/cmssite/gegenrechtsschutz.html", "Gegenrechtsschutz Template"),
        # (
        #     "cmssites/cmssite/gegenrechtsschutz_minimal.html",
        #     "Gegenrechtsschutz Minimal Template",
        # ),
    ]
    # DONATION_LOGIC_PLUGINS = [
    #     "IsDonorPlugin",
    #     "IsNotDonorPlugin",
    #     "IsRecurringDonorPlugin",
    #     "IsNotRecurringDonorPlugin",
    #     "IsRecentDonor",
    #     "IsNotRecentDonor",
    #     "ConcactAllowedDonor",
    #     "ConcactNotAllowedDonor",
    # ]

    # Plugins allowed inside a mailing's email body, DE's list in full: the
    # donation-logic plugins (IsDonorPlugin, IsRecentDonor, CheckDonorTag, ...)
    # came with the fds_donation adoption in P2.
    EMAIL_BODY_PLUGINS = [
        "IsDonorPlugin",
        "IsNotDonorPlugin",
        "IsRecurringDonorPlugin",
        "IsNotRecurringDonorPlugin",
        "IsRecentDonor",
        "IsNotRecentDonor",
        "HasRecentlyUpgraded",
        "CheckDonorTag",
        "HasNotRecentlyUpgraded",
        "ContactAllowedDonor",
        "ContactNotAllowedDonor",
        "IsFormalDonor",
        "IsInformalDonor",
        "IsNewsletterSubscriberPlugin",
        "IsNotNewsletterSubscriberPlugin",
        "EmailDonationButtonPlugin",
        "TextPlugin",
        "PicturePlugin",
        "EmailActionPlugin",
        "EmailSectionPlugin",
        "EmailStoryPlugin",
        "EmailHeaderPlugin",
        "EmailButtonPlugin",
        "IsNewsletterSubscriberPlugin",
        "IsNotNewsletterSubscriberPlugin",
    ]

    CMS_PLACEHOLDER_CONF = {
        "email_body": {
            # Single source of truth: EmailBodyPlugin.child_classes reads
            # EMAIL_BODY_PLUGINS, so deriving the placeholder conf from it keeps
            # the two from drifting apart.
            "plugins": [
                "EmailBodyPlugin",
            ]
            + EMAIL_BODY_PLUGINS,
            "text_only_plugins": [],
            "name": _("E-Mail Body"),
            "language_fallback": True,
            "default_plugins": [],
            "child_classes": {},
            "parent_classes": {},
        }
    }
    CMS_PLUGIN_CONTEXT_PROCESSORS = []  # ["fragdenstaat_at.fds_mailing.utils.add_style"]

    DJANGOCMS_PICTURE_NESTING = True

    # Enabled, matching DE. The django-cms issue this was disabled for
    # (https://github.com/divio/django-cms/issues/5725) is worked around by
    # monkey_patch_cms_cache() in fds_cms/models.py, which AT carries verbatim
    # from DE and calls at import: it adds never-cache headers instead of
    # caching whenever the response must not be shared between users.
    CMS_PAGE_CACHE = True

    # Restrict the content types a Flow can be attached to. Unset, flowcontrol
    # offers *every* installed model in the admin (an empty Q filters nothing),
    # which makes the dropdown unusable. These three are the objects AT actually
    # runs journeys over -- donors, newsletter subscribers and users -- matching
    # DE. fds_donation and fds_newsletter both register flowcontrol actions and
    # triggers already (see their actions.py / triggers.py).
    FLOWCONTROL_CONTENT_TYPES = [
        "fds_donation.donor",
        "fds_newsletter.subscriber",
        "account.user",
    ]

    # Extra template filters available inside flow conditions, on top of
    # flowcontrol's own. theme/filters.py provides has_tag / has_all_tags.
    FLOWCONTROL_TEMPLATE_FILTERS = ["fragdenstaat_at.theme.filters"]

    # Old links with capitalised slugs redirect to the lowercase page instead of
    # 404ing.
    CMS_REDIRECT_TO_LOWERCASE_SLUG = True

    # Route YouTube embeds through the no-cookie domain, as DE does. AT ships
    # cookie_consent, so an embed that sets cookies on load is a consent problem,
    # not just a preference.
    DJANGOCMS_VIDEO_YOUTUBE_EMBED_URL = "https://www.youtube-nocookie.com/embed/{}"

    # django-filer rejects files whose content type does not match the extension.
    # Browsers and some office suites send application/octet-stream for perfectly
    # ordinary uploads, so DE exempts it; without this those uploads fail.
    FILER_REMOVE_FILE_VALIDATORS = [
        "application/octet-stream",
    ]

    # TEXT_ADDITIONAL_TAGS is deprecated in djangocms-text: a tag is allowed by
    # having a key here. Ported from DE, minus its form/input/button/textarea
    # entries -- those widen what CMS editors may inject and AT has no need for
    # them yet (revisit in P2, see MERGE_PLAN.md).
    #
    # `src` matters: without it nh3 strips the src from every iframe, silently
    # breaking video embeds. The previous `{"*": {...}}`-only form did exactly that.
    TEXT_ADDITIONAL_ATTRIBUTES = {
        "iframe": {
            "scrolling",
            "frameborder",
            "webkitallowfullscreen",
            "mozallowfullscreen",
            "allowfullscreen",
            "allow",
            "sandbox",
            "src",
            "style",
            "class",
            "id",
            "height",
            "width",
        },
        "embed": {"type", "src", "width", "height"},
        "summary": {"class"},
        "details": {"class", "open"},
        "textarea": {"class", "id", "name", "rows", "cols", "readonly"},
        "form": {"method", "action", "target"},
        "label": {"for"},
        "input": {"placeholder", "type", "name", "value", "required"},
        "button": {"type", "name", "value"},
        "*": {"style", "class", "id", "hidden", "disabled"},
    }
    TEXT_ADDITIONAL_PROTOCOLS = ("bank",)

    # djangocms-text defaults to TipTap (see djangocms_text/editors.py). DE pins
    # CKEditor 4, and the CKEDITOR_SETTINGS block below is CKEditor toolbar
    # configuration -- without this it was being applied to an editor AT was not
    # actually running. theme/editor.py additionally turns inline editing off.
    TEXT_EDITOR = "fragdenstaat_at.theme.editor.ckeditor4"

    TEXT_EDITOR_SETTINGS = {
        "language": "{{ language }}",
        "skin": "moono-lisa",
        "toolbar": "CMS",
        "toolbar_CMS": [
            ["Undo", "Redo"],
            ["CMSPlugins", "-"],
            ["Format", "Styles"],
            ["TextColor", "BGColor", "-", "PasteText", "PasteFromWord"],
            # ['Scayt'],
            ["Maximize", ""],
            "/",
            [
                "Bold",
                "Italic",
                "Underline",
                "Strike",
                "-",
                "Subscript",
                "Superscript",
                "-",
                "RemoveFormat",
            ],
            ["JustifyLeft", "JustifyCenter", "JustifyRight", "JustifyBlock"],
            ["HorizontalRule"],
            ["NumberedList", "BulletedList"],
            [
                "Outdent",
                "Indent",
                "-",
                # "figureblockquote",
                "-",
                "Link",
                "Unlink",
                "-",
                "Table",
                "CreateDiv",
            ],
            ["ShowBlocks", "Source"],
        ],
        "toolbarCanCollapse": False,
        "extraPlugins": "autocorrect,figureblockquote",
        "autocorrect_replacementTable": {
            "...": "…",
        },
        "removePlugins": "contextmenu,liststyle,tabletools,tableselection",
        "autocorrect_doubleQuotes": "„“",
        "disableNativeSpellChecker": False,
        "entities": False,
        "stylesSet": "default:/static/js/cms/ckeditor.wysiwyg.js",
        "contentsCss": "/static/css/main.css",
        "height": "500px",
    }

    DJANGOCMS_PICTURE_TEMPLATES = [("hero", _("Hero")), ("email", _("Email"))]

    TINYMCE_DEFAULT_CONFIG = {
        "theme": "silver",
        "height": 500,
        "menubar": False,
        "plugins": (
            "autolink,lists,link,charmap,print,preview,anchor,"
            "searchreplace,visualblocks,code,fullscreen,paste,"
            "code,wordcount"
        ),
        "toolbar": (
            "undo redo | h3 h4 h5 | "
            "bold italic | link | bullist numlist blockquote | "
            "removeformat visualblocks code"
        ),
    }

    FILER_ENABLE_PERMISSIONS = True

    @property
    def FILER_STORAGES(self):
        MEDIA_ROOT = self.MEDIA_ROOT
        MEDIA_DOMAIN = ""
        if "https://" in self.MEDIA_URL:
            MEDIA_DOMAIN = "/".join(self.MEDIA_URL.split("/")[:3])
        return {
            "public": {
                "main": {
                    "ENGINE": "filer.storage.PublicFileSystemStorage",
                    "OPTIONS": {
                        "location": os.path.join(MEDIA_ROOT, "media/main"),
                        "base_url": self.MEDIA_URL + "media/main/",
                    },
                    "UPLOAD_TO": "filer.utils.generate_filename.randomized",
                    "UPLOAD_TO_PREFIX": "",
                },
                "thumbnails": {
                    "ENGINE": "filer.storage.PublicFileSystemStorage",
                    "OPTIONS": {
                        "location": os.path.join(MEDIA_ROOT, "media/thumbnails"),
                        "base_url": self.MEDIA_URL + "media/thumbnails/",
                    },
                    "THUMBNAIL_OPTIONS": {
                        "base_dir": "",
                    },
                },
            },
            "private": {
                "main": {
                    "ENGINE": "filer.storage.PrivateFileSystemStorage",
                    "OPTIONS": {
                        "location": os.path.abspath(
                            os.path.join(MEDIA_ROOT, "../private/main")
                        ),
                        "base_url": MEDIA_DOMAIN + "/smedia/main/",
                    },
                    "UPLOAD_TO": "filer.utils.generate_filename.randomized",
                    "UPLOAD_TO_PREFIX": "",
                },
                "thumbnails": {
                    "ENGINE": "filer.storage.PrivateFileSystemStorage",
                    "OPTIONS": {
                        "location": os.path.abspath(
                            os.path.join(MEDIA_ROOT, "../private/thumbnails")
                        ),
                        "base_url": MEDIA_DOMAIN + "/smedia/thumbnails/",
                    },
                    "UPLOAD_TO_PREFIX": "",
                },
            },
        }

    @property
    def FILER_SERVERS(self):
        FILER_STORAGES = self.FILER_STORAGES
        return {
            "private": {
                "main": {
                    "ENGINE": "filer.server.backends.nginx.NginxXAccelRedirectServer",
                    "OPTIONS": {
                        "location": FILER_STORAGES["private"]["main"]["OPTIONS"][
                            "location"
                        ],
                        "nginx_location": "/private_main",
                    },
                },
                "thumbnails": {
                    "ENGINE": "filer.server.backends.nginx.NginxXAccelRedirectServer",
                    "OPTIONS": {
                        "location": FILER_STORAGES["private"]["thumbnails"]["OPTIONS"][
                            "location"
                        ],
                        "nginx_location": "/private_thumbnails",
                    },
                },
            },
        }

    THUMBNAIL_PROCESSORS = (
        "easy_thumbnails.processors.colorspace",
        "easy_thumbnails.processors.autocrop",
        "filer.thumbnail_processors.scale_and_crop_with_subject_location",
        "easy_thumbnails.processors.filters",
    )
    THUMBNAIL_PRESERVE_EXTENSIONS = (
        "png",
        "svg",
    )

    THUMBNAIL_DEFAULT_ALIAS = "default"
    THUMBNAIL_ALIASES = {
        "filer.Image": {
            "colmd4": {"size": (260, 0)},
            "colmd6": {"size": (380, 0)},
            "smcontainer": {
                "size": (520, 0)
            },  # 516px = sm container - padding ; 2x small
            THUMBNAIL_DEFAULT_ALIAS: {"size": (768, 0)},
            "lgcontainer": {
                "size": (940, 0)
            },  # 936px = lg container - padding, but 940 exists already
            "xlcontainer": {
                "size": (1140, 0)
            },  # 1116px = xl container - padding, but 1140 exists already
            "xxlcontainer": {"size": (1296, 0)},
            "lgcontainer@2x": {"size": (1872, 0)},
            "xlcontainer@2x": {"size": (2232, 0)},
            "xxlcontainer@2x": {"size": (2592, 0)},
            "xxxl": {"size": (3840, 0)},
        },
        "": {
            "ogimage": {
                "size": (1200, 630),
                "crop": True,
                "replace_alpha": "#ffffff",
            },
        },
    }
    FDS_THUMBNAIL_ENABLE_AVIF = False

    META_SITE_PROTOCOL = "http"
    META_USE_SITES = True

    @property
    def GEOIP_PATH(self):
        return os.path.join(super(FragDenStaatBase, self).PROJECT_ROOT, "..", "data")

    # TINYMCE_DEFAULT_CONFIG = {
    #     'plugins': "table,spellchecker,paste,searchreplace",
    #     'theme': "advanced",
    #     'cleanup_on_startup': False
    # }

    GDAL_LIBRARY_PATH = os.environ.get("GDAL_LIBRARY_PATH")
    GEOS_LIBRARY_PATH = os.environ.get("GEOS_LIBRARY_PATH")

    # FROIDE_CSRF_MIDDLEWARE = (
    #     "fragdenstaat_at.theme.ilf_middleware.CsrfViewIlfMiddleware"
    # )
    FROIDE_CSRF_MIDDLEWARE = "django.middleware.csrf.CsrfViewMiddleware"

    MIDDLEWARE = [
        "django.middleware.security.SecurityMiddleware",
        "froide.helper.middleware.XForwardedForMiddleware",
        "django.middleware.locale.LocaleMiddleware",  # needs to be before CommonMiddleware
        "django.contrib.sessions.middleware.SessionMiddleware",
        # The one genuine middleware difference from DE, which has this enabled
        # here. Left off because it is inert for AT: its only job is to attach
        # request.site from SITE_ID, and nothing in froide or fragdenstaat_at
        # reads request.site (checked). Enabling it costs a Site lookup per
        # request and buys nothing today -- uncomment if something starts
        # relying on request.site, or for exact parity with DE.
        # "django.contrib.sites.middleware.CurrentSiteMiddleware",
        "django.middleware.common.CommonMiddleware",
        FROIDE_CSRF_MIDDLEWARE,
        "django.contrib.auth.middleware.AuthenticationMiddleware",
        "django.contrib.messages.middleware.MessageMiddleware",
        "fragdenstaat_at.theme.middleware.XFrameOptionsCSPMiddleware",
        "django.contrib.flatpages.middleware.FlatpageFallbackMiddleware",
        "fragdenstaat_at.theme.redirects.PathRedirectFallbackMiddleware",
        "froide.account.middleware.AcceptNewTermsMiddleware",
        "cms.middleware.user.CurrentUserMiddleware",
        "cms.middleware.page.CurrentPageMiddleware",
        "cms.middleware.toolbar.ToolbarMiddleware",
        "fragdenstaat_at.theme.cms_utils.LanguageUtilsMiddleware",
    ]

    CACHES = {
        "default": {
            "LOCATION": "unique-snowflake",
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        }
    }

    ELASTICSEARCH_INDEX_PREFIX = "fragdenstaat_at"
    ELASTICSEARCH_DSL = {
        "default": {
            "hosts": es_hosts(env("DJANGO_ELASTICSEARCH_HOSTS", "localhost:9200"))
        },
    }
    ELASTICSEARCH_DSL_SIGNAL_PROCESSOR = "froide.helper.search.CelerySignalProcessor"

    # ######### Debug ###########

    SITE_NAME = "FragDenStaat.at"
    SITE_EMAIL = "info@fragdenstaat.at"
    SITE_URL = "http://localhost:8000"

    # froide's share_image block emits og:image only when this is set, which is
    # why request and profile pages currently share with no image at all.
    # Absolute by necessity: og:image is fetched by third parties.
    @property
    def SITE_LOGO(self):
        return "{}img/fragdenstaat-share-tile-radial-1200x630.png".format(
            self.STATIC_URL
        )

    # DE 95bde5e8, with AT's address: lets mail_managers() deliver in dev, so
    # problem reports and failed-mailing alerts reach the dev mail sink.
    # Production sets the same value. DE's localhost:800x redirect hosts and
    # CSRF origins in the same hunk are for its multi-site dev setup; AT is
    # single-site (P7.2 group 1).
    MANAGERS = (("FragDenStaat.at", "mail@fragdenstaat.at"),)

    # Domains a mailing may be sent from. fds_mailing.validators reads this
    # unguarded, so without it saving a Mailing raises AttributeError.
    SENDER_DOMAINS = ["fragdenstaat.at"]

    # Lets a donor reach their own subscription pages without a full account.
    PAYMENT_SUBSCRIPTION_ACCESS_FUNC = (
        "fragdenstaat_at.fds_donation.auth.check_subscription_access"
    )

    # WebDAV target for the retention backup taken when a user schedules account
    # cancellation. Unset means the backup is skipped (see theme/tasks.py).
    FDS_LEGAL_BACKUP_URL = env("FDS_LEGAL_BACKUP_URL")
    FDS_LEGAL_BACKUP_CREDENTIALS = env("FDS_LEGAL_BACKUP_CREDENTIALS")

    DEFAULT_CURRENCY = "EUR"
    DEFAULT_CURRENCY_LABEL = "Euro"
    DEFAULT_CURRENCY_SYMBOL = "€"
    DEFAULT_DECIMAL_PLACES = 2
    PAYMENT_HOST = "localhost:8000"
    PAYMENT_USES_SSL = False
    PAYMENT_MODEL = "froide_payment.Payment"
    PAYMENT_CHECK_THRESHOLD = int(env("PAYMENT_CHECK_THRESHOLD", "2000"))
    PAYMENT_VARIANTS = {
        "lastschrift": ("froide_payment.provider.LastschriftProvider", {}),
        "banktransfer": ("froide_payment.provider.BanktransferProvider", {}),
        "default": ("payments.dummy.DummyProvider", {}),
    }

    DONATION_SITE_NAME_OVERRIDE = "Forum Informationsfreiheit"

    DONATION_PROJECTS = [
        ("FOI", "Forum Informationsfreiheit"),  # First project becomes default project
        #  ("CFG", "Code for Germany"),
        #  ("JH", "Jugend hackt"),
        #  ("GM", "Gemeinkosten"),
    ]
    DONATION_BACKUP_URL = env("DONATION_BACKUP_URL")
    DONATION_BACKUP_CREDENTIALS = env("DONATION_BACKUP_CREDENTIALS")

    SECRET_URLS = {
        "admin": "admin",
    }

    ALLOWED_HOSTS = ("*",)
    ALLOWED_REDIRECT_HOSTS = ("*",)

    CREW_GROUP = 2

    DEFAULT_FROM_EMAIL = "FragDenStaat.at <info@fragdenstaat.at>"
    EMAIL_SUBJECT_PREFIX = "[AdminFragDenStaat] "

    DEFAULT_CURRENCY = "EUR"
    DEFAULT_CURRENCY_LABEL = "Euro"
    DEFAULT_CURRENCY_SYMBOL = "€"
    DEFAULT_DECIMAL_PLACES = 2

    # EMAIL_BACKEND = 'djcelery_email.backends.CeleryEmailBackend'

    # FAX_BACKEND = None

    EMAIL_BACKEND = "fragdenstaat_at.theme.email_backend.CustomCeleryEmailBackend"
    CELERY_EMAIL_BACKEND = "froide.foirequest.smtp.EmailBackend"

    @property
    def CELERY_EMAIL_TASK_CONFIG(self):
        # Merge onto froide's ({"queue": "emailsend"}); a plain dict assignment
        # here -- as DE also does -- dropped the queue key and sent per-message
        # mail to the default queue. DE base.py CELERY_TASK_ROUTES() merges the
        # same way.
        config = dict(super().CELERY_EMAIL_TASK_CONFIG)
        config.update(
            {
                "max_retries": None,
                "ignore_result": False,
                "acks_late": True,
                "store_errors_even_if_ignored": True,
            }
        )
        return config

    if "DJANGO_CELERY_BROKER_URL" in os.environ:
        CELERY_BROKER_URL = env("DJANGO_CELERY_BROKER_URL")

    # Fig broker setup
    if "BROKER_1_PORT" in os.environ:
        CELERY_BROKER_PORT = os.environ["BROKER_1_PORT"].replace("tcp://", "")
        BROKER_URL = "amqp://guest:**@%s/" % CELERY_BROKER_PORT

    @property
    def FROIDE_CONFIG(self):
        config = super(FragDenStaatBase, self).FROIDE_CONFIG
        config.update(
            {
                "create_new_publicbody": False,
                "publicbody_empty": False,
                "user_can_hide_web": True,
                "public_body_officials_public": False,
                "public_body_officials_email_public": False,
                "default_law": 13,
                "doc_conversion_binary": "/usr/bin/libreoffice",
                "dryrun": env("FROIDE_DRY_RUN", False),
                "read_receipt": True,
                "delivery_receipt": True,
                "dsn": True,
                "message_handlers": {
                    "email": "froide.foirequest.message_handlers.EmailMessageHandler",
                    "fax": "froide_fax.fax.FaxMessageHandler",
                },
                "delivery_reporter": "froide.foirequest.delivery.PostfixDeliveryReporter",
                "text_analyzer": "fragdenstaat_at.theme.search.get_text_analyzer",
                "search_analyzer": "fragdenstaat_at.theme.search.get_search_analyzer",
                "search_quote_analyzer": "fragdenstaat_at.theme.search.get_search_quote_analyzer",
                "query_preprocessor": "fragdenstaat_at.theme.search.QueryPreprocessor",
                "dryrun_domain": "test.fragdenstaat.at",
                "allow_pseudonym": True,
                "api_activated": True,
                "search_engine_query": (
                    "http://www.google.de/search?as_q=%(query)s&as_epq=&as_oq=&as_eq=&"
                    "hl=en&lr=&cr=&as_ft=i&as_filetype=&as_qdr=all&as_occt=any&"
                    "as_dt=i&as_sitesearch=%(domain)s&as_rights=&safe=images"
                ),
                "suspicious_asn_provider_list": env("SUSPICIOUS_ASN", "").split("|"),
                "show_public_body_employee_name": False,
                "request_throttle": [
                    (5, 5 * 60),  # X requests in X seconds
                    (6, 6 * 60 * 60),
                    (10, 24 * 60 * 60),
                    (20, 7 * 24 * 60 * 60),
                ],
                "message_throttle": [
                    (2, 5 * 60),  # X messages in X seconds
                    (6, 6 * 60 * 60),
                    (8, 24 * 60 * 60),
                ],
                "target_countries": ("DE", "CH", "AT"),
                "greetings": [
                    rec(r"Sehr geehrte Damen und Herren,?"),
                    rec(r"^\s*Name des Absenders\s+(.*)"),
                    rec(r"Hallo\s+(.*)"),
                    rec(
                        r"Sehr geehrt(er? (?:Herr|Frau|Fr\.|Hr\.)?(?: ?Dr\.?)?(?: ?Prof\.?)? .*)"
                    ),
                    rec(r"Sehr (?:Herr|Frau|Fr\.|Hr\.) (.*)"),
                    rec(r"Sehr geehrte(.*)"),
                    rec(r"^\s*Sehr (geehrte[sr]?\s+(?!Damen und Herren).+)"),
                    rec(r"^(?:Von|An|Cc|To|From): (.*)"),
                    rec(r"Sehr geehrt(er? (?:Herr|Frau)(?: ?Dr\.?)?(?: ?Prof\.?)? .*)"),
                    rec(r"^\s*Grü(?:ß|ss)\s+Gott\s+((?:Herr|Frau|Fr\.|Hr\.)\s+.*)"),
                    rec(r"^\s*Sehr ((?:Herr|Frau|Fr\.|Hr\.)\s+.*)"),
                    rec(r"^\s*Sehr (geehrte[\*:_]?[sr]?\s+(?!Damen und Herren).+)"),
                    rec(r"^\s*(?:Von|An|Cc|To|From): (.*)"),
                    rec(r"^\s*Guten\s+Tag\s+(.+)"),
                    rec(r"^\s*(?:Von|An|Cc|To|From): (.*)"),
                    rec(
                        r"^\s*Guten\s+(?:Tag|Morgen|Mittag|Abend),?[ \t\f\v]+([^\r\n]+)"
                    ),
                    rec(r"^\s*(.*) möchte die Nachricht .* zurückrufen\."),
                ],
                "custom_replacements": [
                    rec(r"[Bb][Gg]-[Nn][Rr]\.?\s*\:?\s*([a-zA-Z0-9\s/]+)"),
                    rec(r"(?:Kennwort|Passwort) (?:ist|lautet): (.*)"),
                    rec(r"(?:Kennwort|Passwort): (.*)"),
                    rec(r"Token: ([A-Z0-9]+)"),
                    rec(r"Benutzer: ([\w+.\-]+)"),
                    # Download links that work for anyone who has the URL
                    rec(r"(https?://[^\s<>]+ticketKey=[^\s<>]+)"),
                    rec(r"(https?://[^\s<>]+zustellReferenz=[^\s<>]+)"),
                    rec(r"(https?://we\.tl/[^\s<>]+)"),
                    rec(r"(https?://services\.sendhybrid\.com/[^\s<>]+)"),
                    # FTAPI customers each get their own subdomain
                    rec(r"(https?://(?:[\w\-]+\.)*ftapi\.com/[^\s<>]+)"),
                    # Nextcloud/ownCloud shares: https://cloud.example.at/s/<token>
                    rec(r"(https?://[^\s<>]+/s/[^\s<>]+)"),
                    # Cryptshare servers, whatever the organisation calls the
                    # host (cryptshare.<org>.at, <org>.cryptshare.at, ...); a
                    # path is required so a bare link to the vendor stays
                    rec(r"(https?://[\w.\-]*cryptshare[\w.\-]*/[^\s<>]+)"),
                    rec(r"(https://wetransfer.com/downloads/.*)"),
                    rec(r"(https://send.firefox.com/download/.*)"),
                ],
                "moderation_triggers": [
                    {
                        "name": "nonfoi",
                        "label": _("Non-FOI"),
                        "icon": "fa-ban",
                        "applied_if_actions_applied": [0],
                        "actions": [
                            ("froide.foirequest.moderation.MarkNonFOI",),
                            (
                                "froide.foirequest.moderation.SendUserEmail",
                                "foirequest/emails/non_foi",
                            ),
                        ],
                    },
                    {
                        "name": "warn_user",
                        "label": _("Give warning"),
                        "icon": "fa-minus-circle",
                        "applied_if_actions_applied": [0, 1],
                        "actions": [
                            ("froide.foirequest.moderation.Depublish",),
                            ("froide.foirequest.moderation.ApplyUserTag", "watchlist"),
                            (
                                "froide.foirequest.moderation.SendUserEmail",
                                "moderation/warn_user",
                            ),
                            (
                                "froide.foirequest.moderation.AddUserNote",
                                "{timestamp}: {moderator} send warning ({foirequest})",
                            ),
                        ],
                    },
                ],
                "closings": [
                    rec(
                        r"\b([Mm]it *)?(den *)?(freun\w+|vielen|besten)? "
                        r"*Gr(ü|u|\?)(ß|ss|\?)(?!\s+Gott)(en?)?,?"
                    ),
                    rec(r"\bHochachtungsvoll,?"),
                    rec(r"\bi\. ?A\."),
                    rec(r"\b[iI]m Auftrag"),
                    rec(r"\bMfG"),
                    rec(r"\b(?:Best *regards|Kind *regards|Sincerely),?"),
                ],
                "hide_content_funcs": [
                    lambda email: (
                        email.from_[1]
                        in (
                            "noreply@dhl.com",  # Hide DHL delivery emails
                            "noreply-bscw@itzbund.de",  # Hide BSCW.bund.de auto messages
                        )
                    )
                ],
                "recipient_blocklist_regex": rec(
                    # NOTE: this list is inherited wholesale from DE and is entirely
                    # German (de-mail, BND, bahn.de, jobcenter-ge.de). The generic
                    # entries (noreply/postmaster) earn their keep; the rest should be
                    # reviewed for Austrian relevance during P2.
                    r".*\.de-mail\.de$|^z@bundesnachrichtendienst\.de|"
                    r"^pad\.donotreply@frontex\.europa\.eu|"
                    r"^noreply@.*|^empfangsbestaetigung@bahn\.de$|.*\.local$|^postmaster@.*|"
                    r"^askema\.noreply@ema\.europa\.eu$|^.*@nomail\.ec\.europa\.eu$|"
                    r"^eingangsbestaetigung@jobcenter-ge\.de$"
                ),
                "content_urls": {
                    "terms": "/info/nutzungsbedingungen/",
                    "privacy": "/info/datenschutz/",
                    "about": "/info/ueber/",
                    "help": "/hilfe/",
                    "pseudonym": "/hilfe/datenschutz-und-privatsphare/pseudonyme-nutzung/",
                    "throttled": "/hilfe/fragen-antworten/anfragenanzahl/",
                    "help_postupload_redaction": "/hilfe/plain/datenschutz-und-privatsphare/schwarzungen-durchfuhren/",
                    "help_attachments_management": "/hilfe/plain/fragen-antworten/anhange-verwalten/",
                    "help_request_public": "/hilfe/plain/datenschutz-und-privatsphare/anfrage-nicht-offentlich-stellen/",
                    "help_request_privacy": "/hilfe/datenschutz-und-privatsphare/",  # not /plain/, regular link
                },
                "bounce_enabled": True,
                "bounce_max_age": 60 * 60 * 24 * 14,  # 14 days
                "bounce_format": "bounce+{token}@fragdenstaat.at",
                "unsubscribe_enabled": True,
                "unsubscribe_format": "unsub+{token}@fragdenstaat.at",
                "auto_reply_subject_regex": rec(
                    r"^(Auto-?Reply|Out of office|Out of the office|Abwesenheitsnotiz|"
                    r"Automatische Antwort|automatische Empfangsbestätigung)"
                ),
                "auto_reply_email_regex": rec("^auto(reply|responder|antwort)@"),
                "non_meaningful_subject_regex": [
                    r"^(ifg[- ])?anfrage$",
                    r"^dokumente?$",
                    r"^infos?$",
                    r"^information(en)?$",
                    r"^e-?mails?$",
                    r"^kommunikation$",
                ],
                "address_regex": r"\d{4,5}",
            }
        )
        return config

    SLACK_WEBHOOK_URL = os.environ.get("SLACK_WEBHOOK_URL", "")
    SENTRY_JS_URL = ""
    # Per-page Open Graph images, rendered by an external service. This setting
    # is the switch for the whole feature: empty (the default) means no og:image
    # tags are emitted and social shares fall back to SITE_LOGO. The /_og/ routes
    # stay registered either way so they can be developed against.
    # Shape -- both placeholders are required by the template tag:
    #   https://<host>/api/{hash}?path={path}
    # {path} is the URL-encoded _og/ route the service should screenshot; {hash}
    # is a SHA-256 of the locally rendered template, an opaque cache key that
    # changes whenever the page content does.
    # DE's value: "https://ogimage.frag-den-staat.de/api/{hash}?path={path}"
    FDS_OGIMAGE_URL = env(
        "FDS_OGIMAGE_URL",
        "https://ogimage.frag.denstaat.at/api/{hash}?path={path}",
    )

    TELNYX_APP_ID = os.environ.get("TELNYX_APP_ID", "")
    TELNYX_API_KEY = os.environ.get("TELNYX_API_KEY", "")
    TELNYX_PUBLIC_KEY = os.environ.get("TELNYX_PUBLIC_KEY", "")
    TELNYX_FROM_NUMBER = os.environ.get("TELNYX_FROM_NUMBER", "")

    # FRONTEX_CAPTCHA_MODEL_PATH = os.environ.get("FRONTEX_CAPTCHA_MODEL_PATH", None)

    DJANGOCMS_ICON_SETS = [
        ("fontawesome4", "fa", "Font Awesome 4", "4.7.0"),
    ]

    # djangocms_frontend's icon libraries default to stylesheets served from
    # cdnjs / jsdelivr / Google Fonts: the `icon_tags` add_css_for_icon tag
    # links one into every page that renders an icon, and the admin icon
    # picker loads the same URL to preview icons. Offer only the Font Awesome
    # 4 the site already bundles in main.css, from the copy vendored for the
    # djangocms_icon admin (templates/admin/djangocms_icon/includes/
    # assets.html), so there is a single local FA4 stylesheet.
    # An entry is (icon name list, stylesheet). A name containing a "/" is
    # used as the URL as-is -- hence the lazy static(), resolved once the
    # staticfiles storage is up; a name without one is looked up under
    # djangocms_frontend/icon/vendor/assets/icons-libraries/, which is why the
    # generated name list (scripts/build_icon_picker_assets.py) sits there in
    # our static/ dir. The stylesheet is only ever fetched in the admin, see
    # templates/djangocms_frontend/icon/add_css.html.
    @property
    def DJANGOCMS_FRONTEND_ICON_LIBRARIES(self):
        from django.templatetags.static import static
        from django.utils.functional import lazy

        return {
            "font-awesome4": (
                "font-awesome4.min.json",
                lazy(static, str)("font-awesome/font-awesome.min.css"),
            ),
        }

    LEAFLET_CONFIG = {
        "TILES": [
            (
                "Carto",
                "https://mapsneu.wien.gv.at/basemap/bmapgrau/{type}/google3857/{z}/{y}/{x}.{png}",
                '&copy; Datenquelle: <a href="https://www.basemap.at">basemap.at</a>',
            )
        ],
        "DEFAULT_CENTER": (47.7, 13.35),  # roughly centre of Austria
        "DEFAULT_ZOOM": 7,
    }

    COOKIE_CONSENT_LOG_ENABLED = False
    COOKIE_CONSENT_SECURE = False
