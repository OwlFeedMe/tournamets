import { ArrowRight, Trophy } from 'lucide-react'
import { Link } from 'react-router-dom'
import './PublicLeaderboardSpotlight.css'

export function isLiveCompetition(competition, now = Date.now()) {
  if (!competition?.activa) return false
  const start = Date.parse(competition.competition_start || '')
  const end = Date.parse(competition.competition_end || '')
  return Number.isFinite(start) && start <= now && (!Number.isFinite(end) || end >= now)
}

export default function PublicLeaderboardSpotlight({ competition }) {
  if (!competition?.id) return null
  return (
    <section className="fr-public-board" aria-label={`Leaderboard de ${competition.nombre}`}>
      <span className="fr-public-board__status"><Trophy size={16} aria-hidden="true" />{isLiveCompetition(competition) ? 'En competencia' : 'Resultados'}</span>
      <h2>{competition.nombre}</h2>
      <p>Consulta los puntos y las posiciones por categoría.</p>
      <Link className="fr-public-board__cta" to={`/leaderboard/${competition.id}`}>
        Ver leaderboard <ArrowRight size={22} aria-hidden="true" />
      </Link>
      <span className="fr-public-board__access">Acceso público · Sin inscripción</span>
    </section>
  )
}
