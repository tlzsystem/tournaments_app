from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, FileResponse
from django.utils.text import slugify
from django.utils import timezone
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Q, Prefetch
from .models import Tournament, Player, Team, Match, GoalEvent, Group
from .services import calculate_team_points, get_top_scorers, get_best_goalkeepers, get_tournament_matches, generate_fixture_pdf, generate_players_pdf
from .forms import CustomUserCreationForm, EmailAuthenticationForm, TeamLogoForm, PlayerForm, TeamColorForm, StaffMatchForm
from dal_select2.views import Select2QuerySetView

def tournament_detail(request):
    tournament = Tournament.objects.filter(is_default=True).first()
    groups = tournament.groups.all()

    matches = get_tournament_matches(tournament).select_related('team_a', 'team_b', 'group', 'venue').order_by('date')

    group_matches = matches.filter(fase='group')
    semifinal_matches = matches.filter(fase='semifinal')
    final_matches = matches.filter(fase='final')

    group_tables = []
    for group in groups:
        table = calculate_team_points(group)
        group_tables.append({
            'group': group,
            'posiciones': table
        })

    top_scorers = get_top_scorers(tournament, limit=5)
    best_goalkeepers = get_best_goalkeepers(tournament)

    context = {
        'group_matches': group_matches,
        'semifinal_matches': semifinal_matches,
        'final_matches': final_matches,
        'tournament': tournament,
        'group_tables': group_tables,
        'top_scorers': top_scorers,
        'best_goalkeepers': best_goalkeepers,
    }

    return render(request, 'tournament/index.html', context)

def tournament_detail_view(request, tournament_id):
    tournament = get_object_or_404(Tournament, id=tournament_id)
    groups = tournament.groups.all()

    matches = get_tournament_matches(tournament).select_related('team_a', 'team_b', 'group', 'venue').order_by('date')
    group_matches = matches.filter(fase='group')
    semifinal_matches = matches.filter(fase='semifinal')
    final_matches = matches.filter(fase='final')

    group_tables = []
    for group in groups:
        table = calculate_team_points(group)
        group_tables.append({
            'group': group,
            'posiciones': table
        })

    top_scorers = get_top_scorers(tournament, limit=5)
    best_goalkeepers = get_best_goalkeepers(tournament)

    context = {
        'tournament': tournament,
        'group_matches': group_matches,
        'semifinal_matches': semifinal_matches,
        'final_matches': final_matches,
        'group_tables': group_tables,
        'top_scorers': top_scorers,
        'best_goalkeepers': best_goalkeepers,
    }

    return render(request, 'tournament/index.html', context)


def register_view(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)  
            return redirect('tournament:tournament_index')
    else:
        form = CustomUserCreationForm()
    
    return render(request, 'tournament/register.html', {'form': form})


def login_view(request):
    if request.method == 'POST':
        form = EmailAuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('tournament:tournament_index')
    else:
        form = EmailAuthenticationForm()

    return render(request, 'tournament/login.html', {'form': form})


def fixture_view_tournament(request, tournament_id):
    tournament = get_object_or_404(Tournament, id=tournament_id)
    matches = get_tournament_matches(tournament).select_related('team_a', 'team_b', 'group', 'venue').order_by('date')
    group_matches = matches.filter(fase='group')
    semifinal_matches = matches.filter(fase='semifinal')
    final_matches = matches.filter(fase='final')
    
    context = {
        'tournament': tournament,
        'group_matches': group_matches,
        'semifinal_matches': semifinal_matches,
        'final_matches': final_matches,

    }

    
    return render(request, 'tournament/fixture.html', context)

def fixture_view(request):
    tournament = Tournament.objects.filter(is_default=True).first()
    matches = get_tournament_matches(tournament).select_related('team_a', 'team_b', 'group', 'venue').order_by('date')
    group_matches = matches.filter(fase='group')
    semifinal_matches = matches.filter(fase='semifinal')
    final_matches = matches.filter(fase='final')
    
    context = {
        'tournament': tournament,
        'group_matches': group_matches,
        'semifinal_matches': semifinal_matches,
        'final_matches': final_matches,

    }

    
    return render(request, 'tournament/fixture.html', context)


def players_list_tournament(request, tournament_id):
    tournament = get_object_or_404(Tournament, id=tournament_id)
    teams = Team.objects.filter(groups__tournament=tournament).distinct().prefetch_related('players')

    context = {
            'teams': teams,
            'tournament': tournament,
        }

    return render(request, 'tournament/players_list.html',context)

def players_list(request):
    tournament = Tournament.objects.filter(is_default=True).first()
    teams = Team.objects.filter(groups__tournament=tournament).distinct().prefetch_related('players')

    context = {
            'teams': teams,
            'tournament': tournament,
        }

    return render(request, 'tournament/players_list.html',context)


def team_manager_required(view_func):
    @login_required
    def _wrapped_view(request, *args, **kwargs):
        if not getattr(request.user, 'is_team_manager', False) or not request.user.team:
            messages.error(request, "No tienes permisos de delegado o no tienes un equipo asignado.")
            return redirect('tournament:tournament_index')
        return view_func(request, *args, **kwargs)
    return _wrapped_view

@team_manager_required
def manager_dashboard(request):
    team = request.user.team
    players = team.players.all() 

    if request.method == 'POST' and 'update_logo' in request.POST:
        logo_form = TeamLogoForm(request.POST, request.FILES, instance=team)
        if 'logo' in request.FILES and logo_form.is_valid():
            logo_form.save()
            messages.success(request, "Logo del equipo actualizado con éxito.")
            return redirect('tournament:manager_dashboard')
        else:
            messages.error(request, "Debes seleccionar un archivo de imagen válido.")
    elif request.method == 'POST' and 'delete_logo' in request.POST:
        if team.logo:
            team.logo.delete(save=False)  
            team.logo = None              
            team.save()
            messages.success(request, "El escudo ha sido eliminado.")
        return redirect('tournament:manager_dashboard')
        
    elif request.method == 'POST' and 'update_color' in request.POST:
        color_form = TeamColorForm(request.POST, instance=team)
        if color_form.is_valid():
            color_form.save()
            messages.success(request, "Color del uniforme actualizado con éxito.")
            return redirect('tournament:manager_dashboard')
    
    else:
        logo_form = TeamLogoForm(instance=team)

    context = {
        'team': team,
        'players': players,
        'logo_form': logo_form,
        'color_form': TeamColorForm(instance=team),
    }
    return render(request, 'tournament/manager_dashboard.html', context)


@team_manager_required
def add_player(request):
    team = request.user.team
    if request.method == 'POST':
        form = PlayerForm(request.POST)
        if form.is_valid():
            player = form.save(commit=False)
            player.team = team
            player.save()
            messages.success(request, f"Jugador {player.name} {player.last_name} agregado exitosamente.")
            return redirect('tournament:manager_dashboard')
    else:
        form = PlayerForm()

    return render(request, 'tournament/player_form.html', {'form': form, 'action': 'Agregar'})


@team_manager_required
def edit_player(request, player_id):
    team = request.user.team
    player = get_object_or_404(Player, id=player_id, team=team) 

    if request.method == 'POST':
        form = PlayerForm(request.POST, instance=player)
        if form.is_valid():
            form.save()
            messages.success(request, f"Datos de {player.name} actualizados.")
            return redirect('tournament:manager_dashboard')
    else:
        form = PlayerForm(instance=player)

    return render(request, 'tournament/player_form.html', {'form': form, 'action': 'Editar', 'player': player})


@team_manager_required
def delete_player(request, player_id):
    team = request.user.team
    player = get_object_or_404(Player, id=player_id, team=team)

    if request.method == 'POST':
        player_name = f"{player.name} {player.last_name}"
        player.delete()
        messages.success(request, f"El jugador {player_name} ha sido eliminado.")

    return redirect('tournament:manager_dashboard')


class TeamAutocomplete(Select2QuerySetView):
    def get_queryset(self):
        if not self.request.user.is_authenticated:
            return Team.objects.none()

        qs = Team.objects.all()

        group_id = self.forwarded.get('group', None)

        if group_id:
            qs = qs.filter(groups__id=group_id)
        else:
            return Team.objects.none()

        if self.q:
            qs = qs.filter(name__icontains=self.q)

        return qs


def staff_required(view_func):
    @login_required
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_staff:
            messages.error(request, "No tienes permisos de staff para acceder a la toma de asistencia.")
            return redirect('tournament:tournament_index')
        return view_func(request, *args, **kwargs)
    return _wrapped_view


@staff_required
def attendance_check_view(request, tournament_id=None):
    if tournament_id:
        tournament = get_object_or_404(Tournament, id=tournament_id)
    else:
        tournament = Tournament.objects.filter(is_default=True).first()

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'toggle_player':
            player_id = request.POST.get('player_id')
            player = get_object_or_404(Player, id=player_id)
            player.is_present = not player.is_present
            player.checked_in_at = timezone.now() if player.is_present else None
            player.save(update_fields=['is_present', 'checked_in_at', 'date_updated'])

            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                team_players = player.team.players.all()
                team_present = team_players.filter(is_present=True).count()
                team_total = team_players.count()

                all_players = Player.objects.filter(team__groups__tournament=tournament).distinct()
                total_present = all_players.filter(is_present=True).count()
                total_players = all_players.count()

                return JsonResponse({
                    'status': 'ok',
                    'player_id': player.id,
                    'is_present': player.is_present,
                    'checked_in_at': player.checked_in_at.strftime('%H:%M') if player.checked_in_at else None,
                    'team_id': player.team.id,
                    'team_present': team_present,
                    'team_total': team_total,
                    'total_present': total_present,
                    'total_pending': total_players - total_present,
                })

            estado = "presente" if player.is_present else "ausente"
            messages.success(request, f"{player.name} {player.last_name} marcado como {estado}.")

        elif action == 'mark_team':
            team_id = request.POST.get('team_id')
            present_ids = request.POST.getlist('present_players')
            team = get_object_or_404(Team, id=team_id)
            now = timezone.now()

            for player in team.players.all():
                should_be_present = str(player.id) in present_ids
                if player.is_present != should_be_present:
                    player.is_present = should_be_present
                    player.checked_in_at = now if should_be_present else None
                    player.save(update_fields=['is_present', 'checked_in_at', 'date_updated'])

            messages.success(request, f"Asistencia del equipo {team.name} guardada correctamente.")

        if tournament_id:
            return redirect('tournament:attendance_check_tournament', tournament_id=tournament.id)
        return redirect('tournament:attendance_check')

    teams = Team.objects.filter(groups__tournament=tournament).distinct().prefetch_related('players')

    total_players = 0
    total_present = 0
    teams_data = []

    for team in teams:
        players = list(team.players.all())
        present_count = sum(1 for p in players if p.is_present)
        total_players += len(players)
        total_present += present_count
        teams_data.append({
            'team': team,
            'players': players,
            'present_count': present_count,
            'total_count': len(players),
        })

    context = {
        'tournament': tournament,
        'teams_data': teams_data,
        'total_players': total_players,
        'total_present': total_present,
        'total_pending': total_players - total_present,
    }

    return render(request, 'tournament/attendance_check.html', context)


@staff_required
def staff_matches_view(request, tournament_id=None):
    if tournament_id:
        tournament = get_object_or_404(Tournament, id=tournament_id)
    else:
        tournament = Tournament.objects.filter(is_default=True).first()

    match_form = StaffMatchForm(tournament=tournament)
    show_create_modal = False

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'create_match':
            match_form = StaffMatchForm(request.POST, tournament=tournament)
            if match_form.is_valid():
                new_match = match_form.save()
                messages.success(request, f"Partido {new_match.team_a.name} vs {new_match.team_b.name} creado con éxito.")
                if tournament_id:
                    return redirect('tournament:staff_matches_tournament', tournament_id=tournament.id)
                return redirect('tournament:staff_matches')
            else:
                show_create_modal = True
                messages.error(request, "Por favor corrige los errores en el formulario para crear el partido.")

        elif action == 'update_status':
            match_id = request.POST.get('match_id')
            new_status = request.POST.get('status')
            match = get_object_or_404(Match, id=match_id)
            valid_statuses = dict(Match.status_choices).keys()
            if new_status in valid_statuses:
                match.status = new_status
                match.save(update_fields=['status', 'updated_at'])
                messages.success(
                    request,
                    f"Estado de {match.team_a.name} vs {match.team_b.name} actualizado a '{match.get_status_display()}'."
                )
            if tournament_id:
                return redirect('tournament:staff_matches_tournament', tournament_id=tournament.id)
            return redirect('tournament:staff_matches')

    matches = (
        get_tournament_matches(tournament)
        .select_related('team_a', 'team_b', 'group', 'venue')
        .prefetch_related('goal_events')
        .order_by('date')
    )

    import json
    group_teams_map = {}
    if tournament:
        for grp in Group.objects.filter(tournament=tournament).prefetch_related('teams'):
            group_teams_map[str(grp.id)] = [t.id for t in grp.teams.all()]

    context = {
        'tournament': tournament,
        'matches': matches,
        'match_form': match_form,
        'show_create_modal': show_create_modal,
        'status_choices': Match.status_choices,
        'group_teams_map_json': json.dumps(group_teams_map),
    }

    return render(request, 'tournament/staff_matches.html', context)


@staff_required
def staff_match_detail_view(request, match_id, tournament_id=None):
    match = get_object_or_404(
        Match.objects.select_related('team_a', 'team_b', 'group', 'venue').prefetch_related(
            Prefetch('goal_events', queryset=GoalEvent.objects.select_related('player', 'team').order_by('created_at')),
            'team_a__players',
            'team_b__players',
        ),
        id=match_id,
    )

    if tournament_id:
        tournament = get_object_or_404(Tournament, id=tournament_id)
    elif match.group:
        tournament = match.group.tournament
    else:
        tournament = (
            Tournament.objects.filter(groups__teams=match.team_a).distinct().first()
            or Tournament.objects.filter(is_default=True).first()
        )

    def redirect_to_match():
        if tournament_id:
            return redirect('tournament:staff_match_detail_tournament', tournament_id=tournament.id, match_id=match.id)
        return redirect('tournament:staff_match_detail', match_id=match.id)

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'update_status':
            new_status = request.POST.get('status')
            valid_statuses = dict(Match.status_choices).keys()
            if new_status in valid_statuses:
                match.status = new_status
                match.save(update_fields=['status', 'updated_at'])
                messages.success(request, f"Estado del partido actualizado a '{match.get_status_display()}'.")
            return redirect_to_match()

        elif action == 'add_goal':
            player_id = request.POST.get('player_id')
            is_own_goal = request.POST.get('is_own_goal') == 'on'

            player = get_object_or_404(Player, id=player_id)

            if player.team_id not in (match.team_a_id, match.team_b_id):
                messages.error(request, "El jugador seleccionado no pertenece a ninguno de los equipos del partido.")
            else:
                if is_own_goal:
                    scoring_team = match.team_b if player.team_id == match.team_a_id else match.team_a
                else:
                    scoring_team = player.team

                try:
                    GoalEvent.objects.create(
                        match=match,
                        player=player,
                        team=scoring_team,
                        is_own_goal=is_own_goal,
                    )
                    tipo_gol = " (Autogol)" if is_own_goal else ""
                    messages.success(
                        request,
                        f"⚽ Gol registrado: {player.name} {player.last_name}{tipo_gol} suma para {scoring_team.name}.",
                    )
                except ValueError as e:
                    messages.error(request, str(e))

            return redirect_to_match()

        elif action == 'delete_goal':
            goal_id = request.POST.get('goal_id')
            goal = get_object_or_404(GoalEvent, id=goal_id, match=match)
            player_name = f"{goal.player.name} {goal.player.last_name}" if goal.player else "Jugador"
            team_name = goal.team.name
            goal.delete()
            messages.success(request, f"Se eliminó el gol de {player_name} ({team_name}). Marcador actualizado.")
            return redirect_to_match()

    context = {
        'tournament': tournament,
        'match': match,
        'status_choices': Match.status_choices,
    }

    return render(request, 'tournament/staff_match_detail.html', context)


def export_fixture_pdf(request, tournament_id=None):
    if tournament_id:
        tournament = get_object_or_404(Tournament, id=tournament_id)
    else:
        tournament = Tournament.objects.filter(is_default=True).first()

    matches = (
        get_tournament_matches(tournament)
        .select_related('team_a', 'team_b', 'group', 'venue')
        .order_by('date')
    )
    group_matches = matches.filter(fase='group')
    semifinal_matches = matches.filter(fase='semifinal')
    final_matches = matches.filter(fase='final')

    pdf_buffer = generate_fixture_pdf(tournament, group_matches, semifinal_matches, final_matches)
    slug = slugify(tournament.name) if tournament else 'torneo'
    as_attachment = request.GET.get('inline') != '1'
    return FileResponse(pdf_buffer, as_attachment=as_attachment, filename=f"fixture_{slug}.pdf")


def export_players_pdf(request, tournament_id=None):
    if tournament_id:
        tournament = get_object_or_404(Tournament, id=tournament_id)
    else:
        tournament = Tournament.objects.filter(is_default=True).first()

    teams = Team.objects.filter(groups__tournament=tournament).distinct().prefetch_related('players')
    pdf_buffer = generate_players_pdf(tournament, teams)
    slug = slugify(tournament.name) if tournament else 'torneo'
    as_attachment = request.GET.get('inline') != '1'
    return FileResponse(pdf_buffer, as_attachment=as_attachment, filename=f"plantillas_{slug}.pdf")