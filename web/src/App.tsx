import { useEffect, useState } from 'react'
import { DrinkCard } from './components/DrinkCard'
import { isOnSale, readDrinksFile, type DrinksFile } from './lib/drinks'

const DRINKS_URL = `${import.meta.env.BASE_URL}drinks.json`

type Load =
  | { status: 'loading' }
  | { status: 'error' }
  | { status: 'loaded'; file: DrinksFile }

async function loadDrinks(): Promise<DrinksFile> {
  const response = await fetch(DRINKS_URL)
  if (!response.ok) {
    throw new Error(`drinks.json: HTTP ${response.status}`)
  }
  return readDrinksFile(await response.json())
}

function App() {
  const [load, setLoad] = useState<Load>({ status: 'loading' })

  useEffect(() => {
    let current = true
    loadDrinks()
      .then((file) => {
        if (current) setLoad({ status: 'loaded', file })
      })
      .catch((error: unknown) => {
        console.error(error)
        if (current) setLoad({ status: 'error' })
      })
    return () => {
      current = false
    }
  }, [])

  return (
    <main>
      <h1>카페 음료 영양성분</h1>
      {load.status === 'loading' && <p className="status">불러오는 중…</p>}
      {load.status === 'error' && (
        <p className="status" role="alert">
          데이터를 불러오지 못했어요. 새로고침해 주세요.
        </p>
      )}
      {load.status === 'loaded' && (
        <>
          {load.file.drinks.length === 0 ? (
            <p className="status">음료가 없어요.</p>
          ) : (
            <ul className="drink-list">
              {load.file.drinks.map((drink) => (
                <DrinkCard
                  key={drink.id}
                  drink={drink}
                  onSale={isOnSale(drink, load.file.fetched)}
                />
              ))}
            </ul>
          )}
          <footer className="data-date">데이터 기준: {load.file.version}</footer>
        </>
      )}
    </main>
  )
}

export default App
