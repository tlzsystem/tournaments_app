from django.urls import path
from . import views

app_name = "tournament"
urlpatterns = [
    path('', views.tournament_detail, name='tournament_index'),
    path('tournament/fixture/', views.fixture_view, name='fixture_list'),
    path('tournament/players/', views.players_list, name='players_list'),
    path('tournament/<int:tournament_id>/fixture/', views.fixture_view_tournament, name='fixture_list_tournament'),
    path('tournament/<int:tournament_id>/players/', views.players_list_tournament, name='players_list_tournament'),
    path('tournament/<int:tournament_id>/', views.tournament_detail_view, name='tournament_detail'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('dashboard/', views.manager_dashboard, name='manager_dashboard'),
    path('dashboard/player/add/', views.add_player, name='add_player'),
    path('dashboard/player/<int:player_id>/edit/', views.edit_player, name='edit_player'),
    path('dashboard/player/<int:player_id>/delete/', views.delete_player, name='delete_player'),
    path('attendance/', views.attendance_check_view, name='attendance_check'),
    path('tournament/<int:tournament_id>/attendance/', views.attendance_check_view, name='attendance_check_tournament'),
    path('staff/matches/', views.staff_matches_view, name='staff_matches'),
    path('staff/matches/<int:match_id>/', views.staff_match_detail_view, name='staff_match_detail'),
    path('tournament/<int:tournament_id>/staff/matches/', views.staff_matches_view, name='staff_matches_tournament'),
    path('tournament/<int:tournament_id>/staff/matches/<int:match_id>/', views.staff_match_detail_view, name='staff_match_detail_tournament'),
    path('tournament/fixture/pdf/', views.export_fixture_pdf, name='export_fixture_pdf'),
    path('tournament/<int:tournament_id>/fixture/pdf/', views.export_fixture_pdf, name='export_fixture_pdf_tournament'),
    path('tournament/players/pdf/', views.export_players_pdf, name='export_players_pdf'),
    path('tournament/<int:tournament_id>/players/pdf/', views.export_players_pdf, name='export_players_pdf_tournament'),
    path('team-autocomplete/', views.TeamAutocomplete.as_view(), name='team-autocomplete'),
]