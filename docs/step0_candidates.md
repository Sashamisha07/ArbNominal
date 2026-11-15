# Шаг 0. Перепись кандидатов (2026-11-14)

Полная таблица: `data/candidates.csv` (81 строка, 16 колонок; из них 26 кандидатов, остальные отсеяны с причиной в `notes`). Скрипты: `src/census/`.
Глубина = сумма TVL топ-пулов GeckoTerminal (обе стороны пула, не глубина в одну сторону). Знак «?» = не проверено.
HyperSync: Ethereum, Base, Arbitrum, HyperEVM, Avalanche, Sonic, Scroll, Berachain, Flare — есть (сверено с docs.envio.dev); PulseChain — нет.

## Кандидаты

| Класс | Сеть | Токен | Погашение | Комиссия | Глубина DEX | Объём / предложение | Примечание |
|---|---|---|---|---|---|---|---|
| Liquity v2 | ETH | BOLD | CollateralRegistry.redeemCollateral | 0,5% + baseRate (сейчас 0,887%, сверено) | ~$15,8M | 35,8M в обращении, ~15,1M можно погасить | основной кандидат |
| Liquity v2 | ETH | USDaf | CollateralRegistry | 0,5% + baseRate | ~$449k, цена ~0,988 | 187k в обращении | залог приходит в обёртках ERC-4626, нужна доп. продажа |
| Liquity v2 | HyperEVM | feUSD | CollateralRegistry (прокси) | 0,5% + baseRate | ~$80k | 8,5M в обращении, ~2,65M можно погасить (ветка WHYPE) | лимит — глубина DEX |
| Liquity v1 | ETH | LUSD | TroveManager.redeemCollateral (нужны hints) | 0,5% + baseRate, полураспад 12 ч (сейчас 0,575%, сверено) | ~$13,5M | 26,6M | блок только при TCR<110% |
| Liquity v1 | ETH | THUSD | TroveManager | 0,5% + baseRate (0,87%) | ~$531k | долг троувов ~538k | totalSupply 200M против 540k не объяснено |
| Liquity v1 | PulseChain | USDL | ? | ? | ~$300–400k | 0,93M | нет HyperSync, контракт погашения не найден |
| Liquity v1? | Flare | USDX | ? | ? | ? | 13,7M | не подтверждено, что это форк Liquity |
| PSM | ETH | DAI/USDS↔USDC (LitePSM) | sellGem/buyGem | 0/0 | 158M+ | 2,66B USDC в PSM | без комиссии, конкуренция почти наверняка предельная |
| PSM | Base/Arb | Spark PSM3 (USDC/USDS/sUSDS) | swapExactIn | 0, курс sUSDS через rate provider | $1k–40k | 3,6M / 83M | только мелкий объём |
| PSM | ETH | USD0 (Usual) | redeem | фиксированная (единицы ?) | ~$2,3M | 538M | **под вопросом**: если выплата в KYC-RWA, отсеять |
| PSM | ETH | eUSD, USD3 (Reserve) | redeem → корзина | троттлинг, комиссия ? | $900k / $215k | 24,6M / 1,2M | выплата корзиной токенов, нужны продажи |
| PSM | ETH | USDA, EURA (Angle Transmuter) | swap | динамическая (сейчас 0) | $0,5k / $84k | 0,8M / 1,3M | маргинально |
| ERC-4626 | ETH | sDAI, sUSDS, scrvUSD, sfrxUSD, sDOLA | redeem() | нет | 28M / 10,7M / 15,2M / 19,3M / 10,7M | — | sfrxUSD: previewRedeem вернул 0 — адрес/ABI перепроверить |
| ERC-4626 | ETH | waEthUSDC/USDT/WETH (Balancer v3 boosted) | redeem() | нет | 0,9M / 0,4M / 3,8M | — | лимит — свободная ликвидность Aave |
| ERC-4626 | ETH | wUSDM, sfrxETH | redeem() | нет | 1,34M / 0,35M | — | выход в USDM / frxETH, нужна доп. продажа |

## Отсеяно (главное)
- BOLD на L2 (OP, Base, Arb, Avax, HyperEVM, Scroll) и LUSD на L2 — мостовые токены, погашения нет.
- USND (Nerite, Arb): погасить можно всего ~16k — оставить под наблюдением. AXD (Avalanche) и USDQ (Scroll) — нет глубины. Orki — мёртв. Soneta не найден. NECT (Berachain) — это не v2.
- Форки v1: mkUSD, ULTRA, GRAI, ERN, ZUSD, R, USBD, MUSD — мертвы или без пулов.
- GHO GSM (USDC/USDT на ETH заморожены, cap = 0), USDe, frxUSD, USDM, PYUSD, AUSD — KYC, whitelist или задержка.
- Задержка или очередь: sUSDe, wstETH, ETHx. Мелкие пулы: L2-версии sUSDS, Morpho/Yearn vault-ы, gtUSDC.

## Открытые вопросы до шага 1
1. Глубина посчитана по TVL пулов, а не по проскальзыванию. На шаге 1 будет симуляция свопов.
2. ERC-4626: не измерены maxRedeem и лимиты по утилизации (Aave/Morpho).
3. У USD0, Reserve и THUSD есть непроверенные поля (выплата, троттлинг, supply).
