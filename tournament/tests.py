from datetime import datetime, timedelta
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from .models import Tournament, Team, Group, Match, Venue, Player, GoalEvent, CustomUser
from .services import (
    calculate_team_points,
    get_top_scorers,
    get_best_goalkeepers,
    get_tournament_matches,
    generate_group_round_robin_matches,
)


class FixtureViewTests(TestCase):
    def setUp(self):
        self.tournament = Tournament.objects.create(
            name='Liga Local',
            description='Torneo de prueba',
            start_date='2026-01-01',
            end_date='2026-12-31',
        )
        self.group = Group.objects.create(name='Grupo A', tournament=self.tournament)
        self.team_a = Team.objects.create(name='Equipo A', shirt_color='rojo')
        self.team_b = Team.objects.create(name='Equipo B', shirt_color='azul')
        self.team_c = Team.objects.create(name='Equipo C', shirt_color='verde')
        self.venue = Venue.objects.create(name='Estadio Central')

        self.group.teams.add(self.team_a, self.team_b, self.team_c)

        self.match_1 = Match.objects.create(
            team_a=self.team_a,
            team_b=self.team_b,
            group=self.group,
            date=timezone.make_aware(datetime(2026, 2, 10, 20, 0, 0)),
            venue=self.venue,
            score_team_a=2,
            score_team_b=1,
            status='completed',
        )
        self.match_2 = Match.objects.create(
            team_a=self.team_c,
            team_b=self.team_a,
            group=self.group,
            date=timezone.make_aware(datetime(2026, 2, 12, 18, 30, 0)),
            venue=self.venue,
            score_team_a=0,
            score_team_b=0,
            status='scheduled',
        )

    def test_fixture_lists_all_matches(self):
        response = self.client.get(reverse('tournament:fixture', args=[self.tournament.id]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Fixture')
        self.assertContains(response, 'Equipo A')
        self.assertContains(response, 'Equipo B')
        self.assertContains(response, 'Equipo C')
        self.assertContains(response, '2 - 1')
        self.assertContains(response, '0 - 0')
        self.assertContains(response, 'Estadio Central')


class PlayersViewTests(TestCase):
    def setUp(self):
        self.tournament = Tournament.objects.create(
            name='Liga Local',
            description='Torneo de prueba',
            start_date='2026-01-01',
            end_date='2026-12-31',
        )
        self.group = Group.objects.create(name='Grupo A', tournament=self.tournament)
        self.team_a = Team.objects.create(name='Equipo A', shirt_color='rojo')
        self.team_b = Team.objects.create(name='Equipo B', shirt_color='azul')
        self.group.teams.add(self.team_a, self.team_b)

        self.player_a = Player.objects.create(
            name='Juan',
            last_name='Pérez',
            number=10,
            position='forward',
            team=self.team_a,
        )
        self.player_b = Player.objects.create(
            name='Luis',
            last_name='García',
            number=7,
            position='midfielder',
            team=self.team_b,
        )

    def test_tournament_players_page_lists_all_players(self):
        response = self.client.get(reverse('tournament:players', args=[self.tournament.id]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Jugadores')
        self.assertContains(response, 'Equipo A')
        self.assertContains(response, 'Equipo B')
        self.assertContains(response, self.player_a.name)
        self.assertContains(response, self.player_b.name)


class TournamentDashboardFixtureTests(TestCase):
    def setUp(self):
        self.tournament = Tournament.objects.create(
            name='Liga Local',
            description='Torneo de prueba',
            start_date='2026-01-01',
            end_date='2026-12-31',
        )
        self.group = Group.objects.create(name='Grupo A', tournament=self.tournament)
        self.team_a = Team.objects.create(name='Equipo A', shirt_color='rojo')
        self.team_b = Team.objects.create(name='Equipo B', shirt_color='azul')
        self.group.teams.add(self.team_a, self.team_b)

        self.match = Match.objects.create(
            team_a=self.team_a,
            team_b=self.team_b,
            group=self.group,
            fase='group',
            date=timezone.make_aware(datetime(2026, 2, 10, 20, 0, 0)),
            venue=None,
            score_team_a=2,
            score_team_b=1,
            status='completed',
        )

    def test_dashboard_shows_match_in_fixture_section(self):
        response = self.client.get(reverse('tournament:tournament_index'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Fase de Grupos')
        self.assertContains(response, '10/02')
        self.assertContains(response, 'Equipo A')
        self.assertContains(response, 'Equipo B')


class TopScorersTests(TestCase):
    def setUp(self):
        self.tournament = Tournament.objects.create(
            name='Torneo Actual',
            start_date='2026-01-01',
            end_date='2026-12-31',
        )
        self.other_tournament = Tournament.objects.create(
            name='Otro Torneo',
            start_date='2025-01-01',
            end_date='2025-12-31',
        )
        self.group_a = Group.objects.create(name='Grupo A', tournament=self.tournament)
        self.group_b = Group.objects.create(name='Grupo B', tournament=self.tournament)
        self.other_group = Group.objects.create(name='Grupo X', tournament=self.other_tournament)

        self.team_a = Team.objects.create(name='Equipo A', shirt_color='rojo')
        self.team_b = Team.objects.create(name='Equipo B', shirt_color='azul')
        self.team_c = Team.objects.create(name='Equipo C', shirt_color='verde')
        self.group_a.teams.add(self.team_a)
        self.group_b.teams.add(self.team_b)
        self.other_group.teams.add(self.team_a, self.team_c)

        self.player_a = Player.objects.create(
            name='Juan', last_name='Pérez', number=9, position='forward', team=self.team_a
        )
        self.player_b = Player.objects.create(
            name='Luis', last_name='Gómez', number=10, position='forward', team=self.team_b
        )

        match_date = timezone.make_aware(datetime(2026, 2, 10, 20, 0, 0))
        self.group_match = Match.objects.create(
            team_a=self.team_a, team_b=self.team_b, group=self.group_a, fase='group', date=match_date, status='completed'
        )
        self.semifinal_match = Match.objects.create(
            team_a=self.team_a, team_b=self.team_b, group=None, fase='semifinal', date=match_date, status='completed'
        )
        self.final_match = Match.objects.create(
            team_a=self.team_a, team_b=self.team_b, group=None, fase='final', date=match_date, status='completed'
        )
        self.other_tournament_match = Match.objects.create(
            team_a=self.team_a, team_b=self.team_c, group=self.other_group, fase='group', date=match_date, status='completed'
        )

    def test_top_scorers_includes_group_semifinal_and_final_goals(self):
        # 1 gol en grupos, 1 en semifinal, 1 en final => 3 goles para player_a
        GoalEvent.objects.create(match=self.group_match, player=self.player_a, team=self.team_a, is_own_goal=False)
        GoalEvent.objects.create(match=self.semifinal_match, player=self.player_a, team=self.team_a, is_own_goal=False)
        GoalEvent.objects.create(match=self.final_match, player=self.player_a, team=self.team_a, is_own_goal=False)
        # Autogol en final NO debe sumar para player_a
        GoalEvent.objects.create(match=self.final_match, player=self.player_a, team=self.team_b, is_own_goal=True)
        # Gol en otro torneo NO debe sumar para self.tournament
        GoalEvent.objects.create(match=self.other_tournament_match, player=self.player_a, team=self.team_a, is_own_goal=False)

        # 2 goles solo en semifinal/final para player_b
        GoalEvent.objects.create(match=self.semifinal_match, player=self.player_b, team=self.team_b, is_own_goal=False)
        GoalEvent.objects.create(match=self.final_match, player=self.player_b, team=self.team_b, is_own_goal=False)

        scorers = list(get_top_scorers(self.tournament, limit=5))
        self.assertEqual(len(scorers), 2)
        self.assertEqual(scorers[0].id, self.player_a.id)
        self.assertEqual(scorers[0].goals_scored, 3)
        self.assertEqual(scorers[1].id, self.player_b.id)
        self.assertEqual(scorers[1].goals_scored, 2)

    def test_best_goalkeepers_includes_group_semifinal_and_final_matches(self):
        # Partido de grupos: Equipo A 2 - 1 Equipo B
        self.group_match.score_team_a = 2
        self.group_match.score_team_b = 1
        self.group_match.save()

        # Semifinal (group=None): Equipo A 1 - 0 Equipo B
        self.semifinal_match.score_team_a = 1
        self.semifinal_match.score_team_b = 0
        self.semifinal_match.save()

        # Final (group=None): Equipo A 0 - 2 Equipo B
        self.final_match.score_team_a = 0
        self.final_match.score_team_b = 2
        self.final_match.save()

        # Partido en otro torneo (no debe influir)
        self.other_tournament_match.score_team_a = 0
        self.other_tournament_match.score_team_b = 5
        self.other_tournament_match.save()

        ranking = get_best_goalkeepers(self.tournament)
        by_team = {entry['team'].id: entry for entry in ranking}

        # Equipo A jugó 3 partidos y recibió 1 + 0 + 2 = 3 goles
        self.assertEqual(by_team[self.team_a.id]['matches_played'], 3)
        self.assertEqual(by_team[self.team_a.id]['goals_conceded'], 3)

        # Equipo B jugó 3 partidos y recibió 2 + 1 + 0 = 3 goles
        self.assertEqual(by_team[self.team_b.id]['matches_played'], 3)
        self.assertEqual(by_team[self.team_b.id]['goals_conceded'], 3)


class StaffMatchDetailViewTests(TestCase):
    def setUp(self):
        self.staff_user = CustomUser.objects.create_user(
            email='staff@test.cl', password='password123', is_staff=True
        )
        self.normal_user = CustomUser.objects.create_user(
            email='user@test.cl', password='password123', is_staff=False
        )
        self.tournament = Tournament.objects.create(
            name='Copa Staff', start_date='2026-01-01', end_date='2026-12-31', is_default=True
        )
        self.group = Group.objects.create(name='Grupo A', tournament=self.tournament)
        self.team_a = Team.objects.create(name='Local FC', shirt_color='rojo')
        self.team_b = Team.objects.create(name='Visita FC', shirt_color='azul')
        self.group.teams.add(self.team_a, self.team_b)

        self.player_a = Player.objects.create(
            name='Carlos', last_name='Rojas', number=9, position='forward', team=self.team_a
        )
        self.player_b = Player.objects.create(
            name='Pedro', last_name='Soto', number=10, position='midfielder', team=self.team_b
        )
        self.match = Match.objects.create(
            team_a=self.team_a,
            team_b=self.team_b,
            group=self.group,
            fase='group',
            date=timezone.make_aware(datetime(2026, 3, 15, 19, 0, 0)),
            status='scheduled',
        )
        self.detail_url = reverse(
            'tournament:staff_match_detail_tournament',
            args=[self.tournament.id, self.match.id],
        )

    def test_non_staff_cannot_access_match_detail(self):
        self.client.login(email='user@test.cl', password='password123')
        response = self.client.get(self.detail_url)
        self.assertRedirects(response, reverse('tournament:tournament_index'))

    def test_staff_can_manage_status_and_goals_on_dedicated_view(self):
        self.client.login(email='staff@test.cl', password='password123')

        # 1. Ver vista dedicada del partido
        res = self.client.get(self.detail_url)
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Local FC')
        self.assertContains(res, 'Visita FC')

        # 2. Cambiar estado a En Vivo
        res = self.client.post(self.detail_url, {'action': 'update_status', 'status': 'live'})
        self.assertRedirects(res, self.detail_url)
        self.match.refresh_from_db()
        self.assertEqual(self.match.status, 'live')

        # 3. Registrar gol normal de Local FC
        res = self.client.post(self.detail_url, {'action': 'add_goal', 'player_id': self.player_a.id})
        self.assertRedirects(res, self.detail_url)
        self.match.refresh_from_db()
        self.assertEqual(self.match.score_team_a, 1)
        self.assertEqual(self.match.score_team_b, 0)

        # 4. Registrar autogol de Local FC -> suma a Visita FC
        res = self.client.post(
            self.detail_url,
            {'action': 'add_goal', 'player_id': self.player_a.id, 'is_own_goal': 'on'},
        )
        self.assertRedirects(res, self.detail_url)
        self.match.refresh_from_db()
        self.assertEqual(self.match.score_team_a, 1)
        self.assertEqual(self.match.score_team_b, 1)

        # 5. Quitar el autogol
        own_goal = GoalEvent.objects.get(match=self.match, is_own_goal=True)
        res = self.client.post(self.detail_url, {'action': 'delete_goal', 'goal_id': own_goal.id})
        self.assertRedirects(res, self.detail_url)
        self.match.refresh_from_db()
        self.assertEqual(self.match.score_team_a, 1)
        self.assertEqual(self.match.score_team_b, 0)


class TwoGroupsOfFiveTests(TestCase):
    def setUp(self):
        self.tournament = Tournament.objects.create(
            name='Relámpago 10 Equipos',
            start_date='2026-04-01',
            end_date='2026-04-02',
            is_default=True,
        )
        self.old_tournament = Tournament.objects.create(
            name='Torneo Anterior',
            start_date='2025-04-01',
            end_date='2025-04-02',
        )
        self.group_a = Group.objects.create(name='Grupo A', tournament=self.tournament)
        self.group_b = Group.objects.create(name='Grupo B', tournament=self.tournament)
        self.old_group = Group.objects.create(name='Grupo Viejo', tournament=self.old_tournament)

        self.teams_a = [Team.objects.create(name=f'A{i}', shirt_color='rojo') for i in range(1, 6)]
        self.teams_b = [Team.objects.create(name=f'B{i}', shirt_color='azul') for i in range(1, 6)]
        self.group_a.teams.add(*self.teams_a)
        self.group_b.teams.add(*self.teams_b)
        self.old_group.teams.add(self.teams_a[0], self.teams_a[1])

    def test_empty_group_calculate_team_points_does_not_crash(self):
        empty_group = Group.objects.create(name='Grupo Vacío', tournament=self.tournament)
        self.assertEqual(calculate_team_points(empty_group), [])

    def test_bye_team_ranks_below_active_teams_in_best_goalkeepers(self):
        dt = timezone.make_aware(datetime(2026, 4, 1, 18, 0, 0))
        # En Grupo A (5 equipos): A1 vs A2 (2-1), A3 vs A4 (1-1), A5 tiene fecha libre (PJ=0)
        Match.objects.create(
            team_a=self.teams_a[0], team_b=self.teams_a[1], group=self.group_a,
            fase='group', date=dt, score_team_a=2, score_team_b=1, status='completed'
        )
        Match.objects.create(
            team_a=self.teams_a[2], team_b=self.teams_a[3], group=self.group_a,
            fase='group', date=dt, score_team_a=1, score_team_b=1, status='completed'
        )

        ranking = get_best_goalkeepers(self.tournament)
        played_indices = [i for i, r in enumerate(ranking) if r['matches_played'] > 0]
        bye_indices = [i for i, r in enumerate(ranking) if r['matches_played'] == 0]

        self.assertEqual(len(played_indices), 4)
        self.assertEqual(len(bye_indices), 6)
        self.assertTrue(max(played_indices) < min(bye_indices))

    def test_old_tournament_matches_do_not_leak_into_new_tournament(self):
        dt = timezone.make_aware(datetime(2025, 4, 1, 18, 0, 0))
        old_match = Match.objects.create(
            team_a=self.teams_a[0], team_b=self.teams_a[1], group=self.old_group,
            fase='group', date=dt, score_team_a=3, score_team_b=0, status='completed'
        )
        new_matches = list(get_tournament_matches(self.tournament))
        self.assertNotIn(old_match, new_matches)


class AdminFixtureGeneratorTests(TestCase):
    def setUp(self):
        self.superuser = CustomUser.objects.create_superuser(
            email='admin@test.cl', password='adminpassword123'
        )
        self.tournament = Tournament.objects.create(
            name='Copa Relámpago 2x5',
            start_date='2026-05-10',
            end_date='2026-05-10',
            is_default=True,
        )
        self.group_a = Group.objects.create(name='Grupo A', tournament=self.tournament)
        self.group_b = Group.objects.create(name='Grupo B', tournament=self.tournament)
        self.teams_a = [Team.objects.create(name=f'Equipo A{i}', shirt_color='rojo') for i in range(1, 6)]
        self.teams_b = [Team.objects.create(name=f'Equipo B{i}', shirt_color='azul') for i in range(1, 6)]
        self.group_a.teams.add(*self.teams_a)
        self.group_b.teams.add(*self.teams_b)
        self.venue_1 = Venue.objects.create(name='Cancha 1')
        self.venue_2 = Venue.objects.create(name='Cancha 2')

    def test_round_robin_5_teams_has_no_consecutive_matches_and_exact_25min_slots(self):
        start = timezone.make_aware(datetime(2026, 5, 10, 10, 0, 0))
        matches = generate_group_round_robin_matches(
            group=self.group_a,
            start_datetime=start,
            venue=self.venue_1,
            match_duration_minutes=20,
            break_minutes=5,
        )

        # 5 equipos => 10 partidos únicos
        self.assertEqual(len(matches), 10)
        pairs = {frozenset([m.team_a_id, m.team_b_id]) for m in matches}
        self.assertEqual(len(pairs), 10)

        # Ningún equipo juega dos turnos seguidos y los intervalos son exactamente de 25 min
        for i in range(len(matches) - 1):
            curr_teams = {matches[i].team_a_id, matches[i].team_b_id}
            next_teams = {matches[i + 1].team_a_id, matches[i + 1].team_b_id}
            self.assertEqual(curr_teams & next_teams, set())
            self.assertEqual(matches[i + 1].date - matches[i].date, timedelta(minutes=25))

        # No duplica partidos si se vuelve a ejecutar
        second_run = generate_group_round_robin_matches(
            group=self.group_a, start_datetime=start, venue=self.venue_1
        )
        self.assertEqual(second_run, [])

    def test_admin_action_generates_parallel_fixture_on_two_venues(self):
        self.client.login(email='admin@test.cl', password='adminpassword123')
        changelist_url = reverse('admin:tournament_tournament_changelist')

        # Paso 1: abrir pantalla intermedia de configuración en el Admin
        res = self.client.post(
            changelist_url,
            {
                'action': 'generate_group_fixture',
                '_selected_action': [str(self.tournament.pk)],
            },
        )
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Grupo A')
        self.assertContains(res, 'Grupo B')
        self.assertContains(res, 'Cancha 1')
        self.assertContains(res, 'Cancha 2')

        # Paso 2: confirmar generación en paralelo (20 min + 5 min)
        res = self.client.post(
            changelist_url,
            {
                'action': 'generate_group_fixture',
                '_selected_action': [str(self.tournament.pk)],
                'apply': '1',
                'start_datetime': '2026-05-10T10:00',
                'match_duration': '20',
                'break_minutes': '5',
                'skip_existing': '1',
                f'venue_group_{self.group_a.id}': str(self.venue_1.id),
                f'venue_group_{self.group_b.id}': str(self.venue_2.id),
            },
        )
        self.assertRedirects(res, reverse('admin:tournament_match_changelist'))

        matches_a = list(Match.objects.filter(group=self.group_a).order_by('date'))
        matches_b = list(Match.objects.filter(group=self.group_b).order_by('date'))
        self.assertEqual(len(matches_a), 10)
        self.assertEqual(len(matches_b), 10)
        self.assertTrue(all(m.venue_id == self.venue_1.id for m in matches_a))
        self.assertTrue(all(m.venue_id == self.venue_2.id for m in matches_b))

        # Ambos grupos corren en paralelo en los mismos horarios exactos
        self.assertEqual([m.date for m in matches_a], [m.date for m in matches_b])
