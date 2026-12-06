import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import App from '../src/App'

describe('App shell', () => {
  it('renders the product title and an empty main area', () => {
    render(<App />)
    expect(screen.getByRole('heading', { name: 'Leitor de novels' })).toBeInTheDocument()
    expect(screen.getByRole('main')).toBeEmptyDOMElement()
  })
})
