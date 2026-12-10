import { brandLabel, sizeText, tempLabel, type DrinkRecord } from '../lib/drinks'
import { showValue } from '../lib/format'
import './DrinkCard.css'

type Props = {
  drink: DrinkRecord
  onSale: boolean
}

export function DrinkCard({ drink, onSale }: Props) {
  const temp = tempLabel(drink.temp)
  return (
    <li className="drink-card">
      <div className="drink-card__head">
        <h2 className="drink-card__name">{drink.name}</h2>
        {!onSale && <span className="drink-card__badge">판매 종료</span>}
      </div>
      <p className="drink-card__meta">
        {brandLabel(drink.brand)}
        {temp && ` · ${temp}`}
        {` · ${sizeText(drink)}`}
      </p>
      <dl className="drink-card__numbers">
        <div>
          <dt>칼로리</dt>
          <dd>
            {showValue(drink.kcal)}
            <span className="drink-card__unit">kcal</span>
          </dd>
        </div>
        <div>
          <dt>당류</dt>
          <dd>
            {showValue(drink.sugar_g)}
            <span className="drink-card__unit">g</span>
          </dd>
        </div>
        <div>
          <dt>카페인</dt>
          <dd>
            {showValue(drink.caffeine_mg)}
            <span className="drink-card__unit">mg</span>
          </dd>
        </div>
      </dl>
    </li>
  )
}
