import config

arts = {
    'en' : {
        "content" : "**PLEASE SPECIFY WHICH ART SIZE YOU PREFER**\n\n- Bust - An image of your character/object from the shoulders/chest up.\n- Half-Body - An image of your character/object from the waist/hips up.\n- Full-Body - An image of your character/object in full.",
        'buttons' : [
            {
                'label' : 'Bust',
                'type' : 'commission',
                'cat_id' : config.CATEGORY_ARTS,
                'commission_prefix' : 'bust',
                'content' : '✅ You ordered **Bust**! Go to the channel below to describe your order in more detail.\n'
            },
            {
                'label' : 'Half-Body',
                'type' : 'commission',
                'cat_id' : config.CATEGORY_ARTS,
                'commission_prefix' : 'h-body',
                'content' : '✅ You ordered **Half-Body**! Go to the channel below to describe your order in more detail.\n'
            },
            {
                'label' : 'Full-Body',
                'type' : 'commission',
                'cat_id' : config.CATEGORY_ARTS,
                'commission_prefix' : 'f-body',
                'content' : '✅ You ordered **Full-Body**! Go to the channel below to describe your order in more detail.\n'
            }
        ]
    },
    'ru' : {
        "content" : "**ПОЖАЛУЙСТА УКАЖИТЕ КАКОЙ РАЗМЕР АРТА ВЫ ЖЕЛАЕТЕ**\n\n- Бюст - Изображение вашего персонажа/объекта по плечи/грудь.\n- Половина тела - Изображение вашего персонажа/объекта по таз/бедрам.\n- Полный персонаж - Изображение вашего персонажа/объекта полностью.",
        'buttons' : [
            {
                'label' : 'Бюст',
                'type' : 'commission',
                'cat_id' : config.CATEGORY_ARTS,
                'commission_prefix' : 'bust',
                'content' : '✅ Вы заказали **Бюст**! Перейдите в следующий канал, чтобы уточнить ТЗ.\n'
            },
            {
                'label' : 'Половина тела',
                'type' : 'commission',
                'cat_id' : config.CATEGORY_ARTS,
                'commission_prefix' : 'h-body',
                'content' : '✅ Вы заказали **Половину тела**! Перейдите в следующий канал, чтобы уточнить ТЗ.\n'
            },
            {
                'label' : 'Полный персонаж',
                'type' : 'commission',
                'cat_id' : config.CATEGORY_ARTS,
                'commission_prefix' : 'f-body',
                'content' : '✅ Вы заказали **Полного персонажа**! Перейдите в следующий канал, чтобы уточнить ТЗ.\n'
            }
        ]
    }
}


figura = {
    'en' : {
        'content': '**SELECT THE SIZE OF YOUR MODEL**',
        'buttons': [
            {
                'label': 'Small',
                'type': 'commission',
                'cat_id': config.CATEGORY_FIGURA_ID,
                'commission_prefix': 'figura-s',
                'content': '✅ You ordered **Small** figura model! Go to the channel below to describe your order in more detail.\n'
            },
            {
                'label': 'Medium',
                'type': 'commission',
                'cat_id': config.CATEGORY_FIGURA_ID,
                'commission_prefix': 'figura-m',
                'content': '✅ You ordered **Medium** figura model! Go to the channel below to describe your order in more detail.\n'
            },
            {
                'label': 'Large',
                'type': 'commission',
                'cat_id': config.CATEGORY_FIGURA_ID,
                'commission_prefix': 'figura-l',
                'content': '✅ You ordered **Large** figura model! Go to the channel below to describe your order in more detail.\n'
            }
        ]
    },
    'ru' : {
        'content': '**ВЫБЕРИТЕ РАЗМЕР ВАШЕЙ МОДЕЛИ**',
        'buttons': [
            {
                'label': 'Маленький',
                'type': 'commission',
                'cat_id': config.CATEGORY_FIGURA_ID,
                'commission_prefix': 'figura-s',
                'content': '✅ Вы заказали **Маленький** размер figura! Перейдите в следующий канал, чтобы уточнить ТЗ.\n'
            },
            {
                'label': 'Средний',
                'type': 'commission',
                'cat_id': config.CATEGORY_FIGURA_ID,
                'commission_prefix': 'figura-m',
                'content': '✅ Вы заказали **Средний** размер figura! Перейдите в следующий канал, чтобы уточнить ТЗ.\n'
            },
            {
                'label': 'Большой',
                'type': 'commission',
                'cat_id': config.CATEGORY_FIGURA_ID,
                'commission_prefix': 'figura-l',
                'content': '✅ Вы заказали **Большой** размер figura! Перейдите в следующий канал, чтобы уточнить ТЗ.\n'
            }
        ]
    }
}

root = {
    "en" : {
        'content': '**WHAT WOULD YOU LIKE TO ORDER?**\n\n{PAYMENTS}',
        'buttons': [
            {
                'label': 'Skin',
                'type': 'commission',
                'cat_id': config.CATEGORY_SKIN_ID,
                'commission_prefix': 'skin',
                'content': '✅ You ordered **Skin**! Go to the channel below to describe your order in more detail.\n'
            },
            {
                'label': 'Figura model',
                'type': 'menu',
                'next_tree': figura
            },
            {
                'label': 'Script',
                'type': 'commission',
                'cat_id': config.CATEGORY_SCRIPTS,
                'commission_prefix': 'scr',
                'content': '✅ You ordered **Script**! Go to the channel below to describe your order in more detail.\n'
            },
            {
                'label': 'Item model/texture',
                'type': 'commission',
                'cat_id': config.CATEGORY_ITEM_ID,
                'commission_prefix': 'item',
                'content': '✅ You ordered **Item model/texture**! Go to the channel below to describe your order in more detail.\n'
            },
            {
                'label': 'Arts',
                'type': 'menu',
                'next_tree': arts
            },
            {
                'label': 'Stickers',
                'type': 'commission',
                'cat_id': config.CATEGORY_STICKERS,
                'commission_prefix': 'sti',
                'content': '✅ You ordered **Stickers**! Go to the channel below to describe your order in more detail.\n'
            },
            {
                'label': 'For sale',
                'type': 'commission',
                'cat_id': config.CATEGORY_SALE_ID,
                'commission_prefix': 'sale',
                'content': '✅ You ordered **for sale**! Go to the channel below to describe your order in more detail.\n'
            },
        ]

    },

    "ru" : {
        'content': '**ЧТО БЫ ВЫ ХОТЕЛИ ЗАКАЗАТЬ?**\n\n{PAYMENTS}',
        'buttons': [
            {
                'label': 'Скин',
                'type': 'commission',
                'cat_id': config.CATEGORY_SKIN_ID,
                'commission_prefix': 'skin',
                'content': '✅ Вы заказали **Скин**! Перейдите в следующий канал, чтобы уточнить ТЗ.\n'
            },
            {
                'label': 'Модель Figura',
                'type': 'menu',
                'next_tree': figura
            },
            {
                'label': 'Скрипт',
                'type': 'commission',
                'cat_id': config.CATEGORY_SCRIPTS,
                'commission_prefix': 'scr',
                'content': '✅ Вы заказали **Скрипт**! Перейдите в следующий канал, чтобы уточнить ТЗ.\n'
            },
            {
                'label': 'Текстура/Модель для предмета',
                'type': 'commission',
                'cat_id': config.CATEGORY_ITEM_ID,
                'commission_prefix': 'item',
                'content': '✅ Вы заказали **Текстуру/Модель для предмета**! Перейдите в следующий канал, чтобы уточнить ТЗ.\n'
            },
            {
                'label': 'Арты',
                'type': 'menu',
                'next_tree': arts
            },
            {
                'label': 'Стикеры',
                'type': 'commission',
                'cat_id': config.CATEGORY_STICKERS,
                'commission_prefix': 'sti',
                'content': '✅ Вы заказали **Стикеры**! Перейдите в следующий канал, чтобы уточнить ТЗ.\n'
            },
            {
                'label': 'На продаже',
                'type': 'commission',
                'cat_id': config.CATEGORY_SALE_ID,
                'commission_prefix': 'sale',
                'content': '✅ Вы заказали **На продаже**! Перейдите в следующий канал, чтобы уточнить ТЗ.\n'
            },
        ]
    }
}

