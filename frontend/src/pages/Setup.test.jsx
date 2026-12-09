import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { configFixture, limitsStandard } from '../test/fixtures.js'
import { renderAt } from '../test/render.jsx'
import { notFound, server } from '../test/server.js'

async function fillForm(user, { capacity = '1.5', diameter = '0.2', height = '0.19' } = {}) {
  const capacityInput = await screen.findByLabelText('Capacidad (litros)')
  await user.clear(capacityInput)
  await user.type(capacityInput, capacity)
  await user.clear(screen.getByLabelText('Diámetro (metros)'))
  await user.type(screen.getByLabelText('Diámetro (metros)'), diameter)
  await user.clear(screen.getByLabelText('Altura (metros)'))
  await user.type(screen.getByLabelText('Altura (metros)'), height)
}

const submit = (user) => user.click(screen.getByRole('button', { name: 'Guardar configuración' }))

describe('pantalla de setup', () => {
  it('carga la configuración actual en el formulario', async () => {
    renderAt('/setup')
    expect(await screen.findByLabelText('Capacidad (litros)')).toHaveValue(configFixture.capacity_l)
    expect(screen.getByLabelText('Archivar datos crudos cada')).toHaveValue('3')
  })

  it.each([
    ['0.09', /entre 0.1 y 2 L/i],
    ['2.01', /entre 0.1 y 2 L/i],
  ])('rechaza la capacidad %s L sin llamar a la API', async (capacity, message) => {
    let called = false
    server.use(
      http.put('/api/config', () => {
        called = true
        return HttpResponse.json({})
      }),
    )
    const user = userEvent.setup()
    renderAt('/setup')
    await fillForm(user, { capacity })
    await submit(user)

    expect(screen.getByText(message, { selector: '.field-error' })).toBeInTheDocument()
    expect(screen.getByLabelText('Capacidad (litros)')).toHaveAttribute('aria-invalid', 'true')
    expect(called).toBe(false)
  })

  it('rechaza diámetro y altura no positivos', async () => {
    const user = userEvent.setup()
    renderAt('/setup')
    await fillForm(user, { diameter: '0', height: '-1' })
    await submit(user)
    expect(screen.getByText('El diámetro debe ser mayor que 0')).toBeInTheDocument()
    expect(screen.getByText('La altura debe ser mayor que 0')).toBeInTheDocument()
  })

  it('guarda una configuración válida con el payload esperado', async () => {
    let body
    let client
    server.use(http.get('/api/config', notFound))
    server.use(
      http.put('/api/config', async ({ request }) => {
        body = await request.json()
        client = request.headers.get('X-Client')
        return HttpResponse.json({ ...body, version: 1, updated_at: '', computed_volume_l: 1, warning: null })
      }),
    )
    const user = userEvent.setup()
    renderAt('/setup')
    await fillForm(user, { capacity: '1.5' })
    await user.selectOptions(screen.getByLabelText('Archivar datos crudos cada'), '5')
    await user.selectOptions(screen.getByLabelText('Conservar históricos durante'), '4')
    await submit(user)

    expect(await screen.findByText(/Configuración guardada \(versión 1\)/)).toBeInTheDocument()
    expect(body).toEqual({
      capacity_l: 1.5,
      diameter_m: 0.2,
      height_m: 0.19,
      raw_retention_days: 5,
      history_retention_weeks: 4,
    })
    expect(client).toBe('web')
  })

  it('advierte (sin bloquear) si el volumen no coincide con la capacidad', async () => {
    const user = userEvent.setup()
    renderAt('/setup')
    await fillForm(user, { capacity: '2.0' })
    expect(screen.getByText(/más de un 10 % distinto/)).toBeInTheDocument()
    await submit(user)
    expect(await screen.findByText(/Configuración guardada/)).toBeInTheDocument()
  })

  it('en el perfil estándar acepta recipientes pequeños y lo indica', async () => {
    let body
    server.use(
      http.get('/api/limits', () => HttpResponse.json(limitsStandard)),
      http.get('/api/config', notFound),
      http.put('/api/config', async ({ request }) => {
        body = await request.json()
        return HttpResponse.json({ ...body, version: 1, updated_at: '', computed_volume_l: 5.97, warning: null })
      }),
    )
    const user = userEvent.setup()
    renderAt('/setup')
    expect(await screen.findByText(/Banco de pruebas: esta instancia acepta/)).toBeInTheDocument()
    expect(screen.getByText('Banco de pruebas', { selector: '.badge-text' })).toBeInTheDocument()
    expect(screen.getByText('Entre 0.1 y 2 L')).toBeInTheDocument()

    await fillForm(user, { capacity: '450', diameter: '0.2', height: '0.19' })
    await submit(user)
    expect(screen.getByText('La capacidad debe estar entre 0.1 y 2 L')).toBeInTheDocument()
    expect(body).toBeUndefined()

    await fillForm(user, { capacity: '2', diameter: '0.2', height: '0.19' })
    await submit(user)
    expect(await screen.findByText(/Configuración guardada/)).toBeInTheDocument()
    expect(body.capacity_l).toBe(2)
  })

  it('muestra el aviso del banco de pruebas', async () => {
    renderAt('/setup')
    expect(await screen.findByLabelText('Capacidad (litros)')).toBeInTheDocument()
    expect(screen.getByText(/Banco de pruebas: esta instancia acepta/)).toBeInTheDocument()
  })

  it('muestra los errores de validación del servidor', async () => {
    server.use(
      http.put('/api/config', () =>
        HttpResponse.json(
          { detail: [{ loc: ['body', 'capacity_l'], msg: 'Valor fuera de rango' }] },
          { status: 422 },
        ),
      ),
    )
    const user = userEvent.setup()
    renderAt('/setup')
    await fillForm(user)
    await submit(user)
    expect(await screen.findByText('Valor fuera de rango')).toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('No se pudo guardar'))
  })
})
