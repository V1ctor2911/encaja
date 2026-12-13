import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import ProtectedRoute from './components/ProtectedRoute'
import DetalleOferta from './pages/DetalleOferta'
import Login from './pages/Login'
import Ofertas from './pages/Ofertas'
import SubirCV from './pages/SubirCV'

export default function App() {
  return (
    <Routes>
      <Route path="/acceso" element={<Login />} />
      <Route element={<ProtectedRoute />}>
        <Route element={<Layout />}>
          <Route path="/subir-cv" element={<SubirCV />} />
          <Route path="/ofertas" element={<Ofertas />} />
          <Route path="/ofertas/:offerId" element={<DetalleOferta />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/subir-cv" replace />} />
    </Routes>
  )
}
