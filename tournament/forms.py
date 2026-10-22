from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from .models import CustomUser, Team, Player, Match, GoalEvent, Group, Venue
from dal_select2.widgets import ModelSelect2
from django.core.exceptions import ValidationError

class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(
        label="Correo electrónico",
        widget=forms.EmailInput(attrs={'class': 'form-control'}),
        error_messages={
            'unique': 'Este correo electrónico ya se encuentra registrado. Por favor, inicia sesión o usa otro.'
        }
    )
    team = forms.ModelChoiceField(
        queryset=Team.objects.none(),
        required=True,
        empty_label="Selecciona tu equipo",
        label="Equipo que representas",
        widget=forms.Select(attrs={'class': 'form-control'})
    )

    class Meta(UserCreationForm.Meta):
        model = CustomUser
        fields = ('email', 'first_name', 'last_name', 'team')
        widgets = {
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'password1': forms.PasswordInput(attrs={'class': 'form-control'}),
            'password2': forms.PasswordInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['team'].queryset = Team.objects.filter(managers__isnull=True)
        
    def save(self, commit=True):
        user = super().save(commit=False)
        user.is_team_manager = True
        if commit:
            user.save()
            self.save_m2m()
        return user


class EmailAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(
        label="Correo electrónico",
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'ejemplo@correo.com'})
    )
    password = forms.CharField(
        label="Contraseña",
        widget=forms.PasswordInput(attrs={'class': 'form-control'})
    )
    

class TeamLogoForm(forms.ModelForm):
    class Meta:
        model = Team
        fields = ['logo']
        widgets = {
            'logo': forms.ClearableFileInput(attrs={'class': 'form-control', 'accept': 'image/*'})
        }

class PlayerForm(forms.ModelForm):
    position = forms.ChoiceField(
        choices=[
            ('', ' - Selecciona una posición - ' ),
            *Player.position_choices,
        ],
        widget=forms.Select(attrs={'class': 'form-control'}),
    )

    class Meta:
        model = Player
        fields = ['name', 'last_name', 'number', 'position', 'is_captain']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nombre'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Apellido'}),
            'number': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Dorsal'}),
        }
        
class TeamColorForm(forms.ModelForm):
    class Meta:
        model = Team
        fields = ['shirt_color']
        widgets = {
            'shirt_color': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Color del uniforme (e.g., rojo, azul, verde)'}),
        }
        
        
class MatchAdminForm(forms.ModelForm):
    class Meta:
        model = Match
        fields = '__all__'
        widgets = {
            'team_a': ModelSelect2(
                url='tournament:team-autocomplete',
                forward=['group']  
            ),
            'team_b': ModelSelect2(
                url='tournament:team-autocomplete',
                forward=['group']
            ),
        }
        
class GoalEventForm(forms.ModelForm):
    class Meta:
        model = GoalEvent
        fields = '__all__'

    def clean(self):
        cleaned_data = super().clean()
        player = cleaned_data.get('player')
        team = cleaned_data.get('team')
        is_own_goal = cleaned_data.get('is_own_goal', False)

        if player and team:
            # Caso 1: Gol normal pero el jugador no pertenece al equipo asignado
            if not is_own_goal and player.team != team:
                raise ValidationError({
                    'player': f"El jugador {player.name} {player.last_name} pertenece a {player.team.name}, no a {team.name}."
                })

            # Caso 2: Autogol pero el equipo asignado es el mismo del jugador
            if is_own_goal and player.team == team:
                raise ValidationError({
                    'team': "En un autogol, el equipo asignado para sumar el punto debe ser el rival."
                })

        return cleaned_data


class StaffMatchForm(forms.ModelForm):
    date = forms.DateTimeField(
        label="Fecha y Hora",
        widget=forms.DateTimeInput(
            attrs={'type': 'datetime-local', 'class': 'form-control'},
            format='%Y-%m-%dT%H:%M'
        ),
        input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M']
    )

    class Meta:
        model = Match
        fields = ['fase', 'group', 'team_a', 'team_b', 'date', 'venue', 'status']
        labels = {
            'fase': 'Fase',
            'group': 'Grupo',
            'team_a': 'Equipo Local (A)',
            'team_b': 'Equipo Visitante (B)',
            'venue': 'Sede / Cancha',
            'status': 'Estado Inicial',
        }
        widgets = {
            'fase': forms.Select(attrs={'class': 'form-select', 'id': 'id_match_fase'}),
            'group': forms.Select(attrs={'class': 'form-select', 'id': 'id_match_group'}),
            'team_a': forms.Select(attrs={'class': 'form-select', 'id': 'id_match_team_a'}),
            'team_b': forms.Select(attrs={'class': 'form-select', 'id': 'id_match_team_b'}),
            'venue': forms.Select(attrs={'class': 'form-select'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, tournament=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.tournament = tournament
        if tournament:
            self.fields['group'].queryset = Group.objects.filter(tournament=tournament)
            self.fields['team_a'].queryset = Team.objects.filter(groups__tournament=tournament).distinct()
            self.fields['team_b'].queryset = Team.objects.filter(groups__tournament=tournament).distinct()
        self.fields['group'].empty_label = "- Sin grupo (Semifinal/Final) -"
        self.fields['venue'].empty_label = "- Seleccionar sede -"

    def clean(self):
        cleaned_data = super().clean()
        fase = cleaned_data.get('fase')
        group = cleaned_data.get('group')
        team_a = cleaned_data.get('team_a')
        team_b = cleaned_data.get('team_b')

        if team_a and team_b and team_a == team_b:
            raise ValidationError("El equipo local y el equipo visitante no pueden ser el mismo.")

        if fase == 'group':
            if not group:
                self.add_error('group', "Debes seleccionar un grupo para un partido de Fase de Grupos.")
            else:
                group_teams = group.teams.all()
                if team_a and team_a not in group_teams:
                    self.add_error('team_a', f"{team_a.name} no pertenece a {group.name}.")
                if team_b and team_b not in group_teams:
                    self.add_error('team_b', f"{team_b.name} no pertenece a {group.name}.")

        return cleaned_data