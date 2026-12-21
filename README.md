# GLM-5.4: пять тестов / five tests

**📺 YouTube-канал / YouTube channel:** [Ботанутый Костя](https://www.youtube.com/@kosti_neuro)

[Играть и скачать результаты (RU)](https://kostikoneuro.github.io/glm-5-4-solo/?lang=ru) · [Play the results (EN)](https://kostikoneuro.github.io/glm-5-4-solo/?lang=en)

[Смотреть ролик на YouTube](https://youtu.be/w8xKKYpwIcE) · [Watch the video (in Russian)](https://youtu.be/w8xKKYpwIcE)

GLM-5.4 (Zhipu) в родном ZCode на максимальных размышлениях: пять заданий, по одному промпту, без правок. Моя оценка 46/50.

| # | Тест / Test | Время | Токены | По API GLM-5.3, оценка | Оценка |
|---|---|---:|---:|---:|---:|
| 01 | [Крокодил-стоматолог / The crocodile dentist](https://kostikoneuro.github.io/glm-5-4-solo/1-svg/?lang=ru) | 1:43:25 | 32,6 млн | ≈ $10,78 | 9/10 |
| 02 | [Будильник для хомяка / The Hamster Alarm](https://kostikoneuro.github.io/glm-5-4-solo/2-goldberg/?lang=ru) | 1:37:09 | 58,9 млн | ≈ $18,25 | 10/10 |
| 03 | [Аксолотль Аксо на рабочем столе / Axo, the desktop axolotl](https://kostikoneuro.github.io/glm-5-4-solo/3-desktop-pet/?lang=ru) | 2:13:08 | 59,9 млн | ≈ $17,29 | 10/10 |
| 04 | [Мини-гольф Wormhole Cove / Wormhole Cove mini golf](https://kostikoneuro.github.io/glm-5-4-solo/4-minigolf/?lang=ru) | 40:05 | 9,7 млн | ≈ $3,58 | 9/10 |
| 05 | [Клетка с хомяками Hamster Hollow / Hamster Hollow](https://kostikoneuro.github.io/glm-5-4-solo/5-hamsters/?lang=ru) | 1:17:27 | 23,3 млн | ≈ $7,84 | 8/10 |
| | **Итого / Total** | **7:31:14** | **184,5 млн** | **≈ $57,74** | **46/50** |

Из 184,5 млн токенов 180,2 млн взяты из кэша. Тесту 02 понадобился второй запуск, а тесту 04 третий из-за доступа к API; оборванные попытки в суммы не входят.

**Про деньги это оценка.** Цены за токен по API у GLM-5.4 пока нет, она доступна по подписке GLM Coding Plan. Доллары в таблице посчитаны по прайсу прошлой модели GLM-5.3 на [docs.z.ai](https://docs.z.ai/guides/overview/pricing): $1,40 вход, $0,26 вход из кэша, $4,40 выход за 1 млн токенов. Картинки для питомца модель сделала через kie.ai: 17 штук, $0,51.

Файлы модели лежат без изменений: `1-svg/scene.svg`, `*/game/`, исходники питомца в `3-desktop-pet/source`. Готовое приложение для Windows 11: распакуйте [axo-desktop-pet.zip](3-desktop-pet/axo-desktop-pet.zip) и запустите `Axo.exe`. Аксо читает буфер обмена, чтобы реагировать, и может повторить в облачке скопированное число; сети в приложении нет. Matter.js (тест 02) и Three.js (тест 05) грузятся с CDN.

The model files are unchanged. Axo is a ready Windows 11 app: unzip `axo-desktop-pet.zip` and double-click `Axo.exe`. Costs are an estimate at GLM-5.3 API prices, as GLM-5.4 has no API price yet.

[Telegram](https://t.me/kostik_neuro) · [YouTube](https://www.youtube.com/@kosti_neuro)

## License · Лицензия

© 2026 Ботанутый Костя. All rights reserved. Play and read the code freely; copying, re-uploading the games to other sites (Yandex Games, Poki, CrazyGames, itch.io…) or selling them needs written permission. Details and third-party licenses: [LICENSE](LICENSE). Original: https://rating.kostya.app

Играть и смотреть код можно; копировать, перезаливать игры на другие площадки и продавать — только с письменного разрешения. Подробно: [LICENSE](LICENSE).
