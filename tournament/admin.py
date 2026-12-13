from datetime import datetime
from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from django.db import transaction
from django.shortcuts import render, redirect
from django.urls import reverse
from django.utils import timezone
from .models import Tournament, Team, Match, GoalEvent, Player, Group, Venue, CustomUser
from .forms import MatchAdminForm, GoalEventForm
from .services import generate_group_round_robin_matches


def _handle_generate_fixture_action(modeladmin, request, selected_objects, groups, action_name):
    """
    Maneja la página intermedia y ejecución de la acción del admin para generar
    partidos Round-Robin en paralelo (20 min + 5 min descanso por defecto).
    """
    groups_list = list(groups.select_related('tournament').prefetch_related('teams').order_by('tournament_id', 'id'))
    venues = list(Venue.objects.all().order_by('id'))

    groups_info = []
    for idx, grp in enumerate(groups_list):
        teams_count = grp.teams.count()
        expected_matches = (teams_count * (teams_count - 1)) // 2 if teams_count >= 2 else 0
        existing_matches = grp.matches.filter(fase='group').count()
        default_venue_id = venues[idx % len(venues)].id if venues else None
        groups_info.append({
            'group': grp,
            'teams_count': teams_count,
            'expected_matches': expected_matches,
            'existing_matches': existing_matches,
            'default_venue_id': default_venue_id,
        })

    if groups_list and groups_list[0].tournament and groups_list[0].tournament.start_date:
        default_start_str = f"{groups_list[0].tournament.start_date.strftime('%Y-%m-%d')}T09:00"
    else:
        default_start_str = timezone.localtime(timezone.now()).strftime('%Y-%m-%dT09:00')

    error_message = None

    if 'apply' in request.POST:
        raw_dt = request.POST.get('start_datetime', '').strip()
        try:
            parsed_dt = datetime.strptime(raw_dt, '%Y-%m-%dT%H:%M')
            start_datetime = timezone.make_aware(parsed_dt) if timezone.is_naive(parsed_dt) else parsed_dt
            match_duration = int(request.POST.get('match_duration', 20))
            break_minutes = int(request.POST.get('break_minutes', 5))
            if match_duration < 1 or break_minutes < 0:
                raise ValueError("La duración debe ser mayor a 0 y el descanso no puede ser negativo.")
        except (ValueError, TypeError):
            error_message = "Por favor ingresa una fecha/hora y tiempos válidos."
        else:
            skip_existing = request.POST.get('skip_existing') == '1'
            total_created = 0
            skipped_groups = []
            insufficient_groups = []

            with transaction.atomic():
                for item in groups_info:
                    grp = item['group']
                    if item['teams_count'] < 2:
                        insufficient_groups.append(grp.name)
                        continue
                    if skip_existing and item['existing_matches'] > 0:
                        skipped_groups.append(grp.name)
                        continue

                    venue_id = request.POST.get(f'venue_group_{grp.id}')
                    venue = Venue.objects.filter(id=venue_id).first() if venue_id else None

                    created = generate_group_round_robin_matches(
                        group=grp,
                        start_datetime=start_datetime,
                        venue=venue,
                        match_duration_minutes=match_duration,
                        break_minutes=break_minutes,
                        skip_if_exists=skip_existing,
                    )
                    total_created += len(created)

            if total_created > 0:
                modeladmin.message_user(
                    request,
                    f"Se generaron automáticamente {total_created} partido(s) de Fase de Grupos "
                    f"(bloques cada {match_duration + break_minutes} min en paralelo).",
                    level=messages.SUCCESS,
                )
            if skipped_groups:
                modeladmin.message_user(
                    request,
                    f"Grupos omitidos por ya tener partidos creados: {', '.join(skipped_groups)}.",
                    level=messages.WARNING,
                )
            if insufficient_groups:
                modeladmin.message_user(
                    request,
                    f"Grupos omitidos por tener menos de 2 equipos: {', '.join(insufficient_groups)}.",
                    level=messages.WARNING,
                )

            return redirect(reverse('admin:tournament_match_changelist'))

    context = {
        **modeladmin.admin_site.each_context(request),
        'title': 'Generar Fixture Automático (Fase de Grupos)',
        'selected_objects': selected_objects,
        'action_checkbox_name': admin.helpers.ACTION_CHECKBOX_NAME,
        'action_name': action_name,
        'groups_info': groups_info,
        'venues': venues,
        'default_start_datetime': request.POST.get('start_datetime', default_start_str),
        'default_match_duration': request.POST.get('match_duration', 20),
        'default_break_minutes': request.POST.get('break_minutes', 5),
        'error_message': error_message,
        'cancel_url': request.get_full_path(),
    }
    return render(request, 'admin/tournament/generate_fixture.html', context)


class GoalEventInline(admin.TabularInline):
    model = GoalEvent
    form = GoalEventForm
    extra = 1
    fields = ('player', 'team', 'is_own_goal')

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        resolved = request.resolver_match
        match_id = resolved.kwargs.get('object_id')
        if match_id:
            try:
                match = Match.objects.get(pk=match_id)
                if db_field.name == "team":
                    kwargs["queryset"] = Team.objects.filter(id__in=[match.team_a.id, match.team_b.id])

                if db_field.name == "player":
                    kwargs["queryset"] = Player.objects.filter(team__in=[match.team_a, match.team_b], active=True)
            except Match.DoesNotExist:
                pass
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(Tournament)
class TournamentAdmin(admin.ModelAdmin):
    list_display = ('name', 'start_date', 'end_date', 'active', 'is_default')
    list_filter = ('active', 'is_default')
    actions = ['generate_group_fixture']

    @admin.action(description='⚡ Generar fixture automático de Fase de Grupos (20 min + 5 min)')
    def generate_group_fixture(self, request, queryset):
        groups = Group.objects.filter(tournament__in=queryset)
        return _handle_generate_fixture_action(self, request, queryset, groups, 'generate_group_fixture')


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ('name', 'tournament', 'teams_count', 'matches_count')
    list_filter = ('tournament',)
    filter_horizontal = ('teams',)
    actions = ['generate_group_fixture']

    @admin.display(description='Equipos')
    def teams_count(self, obj):
        return obj.teams.count()

    @admin.display(description='Partidos (Grupos)')
    def matches_count(self, obj):
        return obj.matches.filter(fase='group').count()

    @admin.action(description='⚡ Generar fixture automático de Fase de Grupos (20 min + 5 min)')
    def generate_group_fixture(self, request, queryset):
        return _handle_generate_fixture_action(self, request, queryset, queryset, 'generate_group_fixture')


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    form = MatchAdminForm
    list_display = ('date', 'group', 'fase', 'team_a', 'score_team_a', 'score_team_b', 'team_b', 'venue', 'status')
    list_filter = ('fase', 'status', 'group', 'venue')
    ordering = ('date',)
    inlines = [GoalEventInline]


@admin.register(GoalEvent)
class GoalEventAdmin(admin.ModelAdmin):
    list_display = ('match', 'player', 'team', 'is_own_goal')


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    model = CustomUser
    ordering = ('email',)
    search_fields = ('email', 'first_name', 'last_name')
    list_display = ('email', 'first_name', 'last_name', 'team', 'is_staff', 'is_active', 'is_team_manager')

    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'password1', 'password2', 'team', 'is_team_manager'),
        }),
    )
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Información Personal', {'fields': ('first_name', 'last_name')}),
        ('Información de Torneo', {'fields': ('team', 'is_team_manager')}),
        ('Permisos', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Fechas importantes', {'fields': ('last_login', 'date_joined') if hasattr(CustomUser, 'date_joined') else ('last_login',)}),
    )


admin.site.register(Team)
admin.site.register(Player)
admin.site.register(Venue)
