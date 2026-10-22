from django.db.models import Q, Count, Sum
from .models import  Team,   Player

def calculate_team_points(group):

    stats = {}
    for team in group.teams.all():
        stats[team.id] = {
            'team': team,
            'pj': 0,  # Partidos jugados
            'pg': 0,  # Partidos ganados 
            'pe': 0,  # Partidos empatados
            'pp': 0,  # Partidos perdidos
            'gf': 0,  # Goles a favor
            'gc': 0,  # Goles en contra
            'dg': 0,  # Diferencia de goles
            'pts': 0, # Puntos
        }

        matches = group.matches.filter(fase='group', status='completed')
    for match in matches:
        if not match.team_a or not match.team_b:
            continue
        team_a_stats = stats[match.team_a.id]
        team_b_stats = stats[match.team_b.id]

        team_a_stats['pj'] += 1
        team_b_stats['pj'] += 1

        team_a_stats['gf'] += match.score_team_a
        team_a_stats['gc'] += match.score_team_b 
        team_b_stats['gf'] += match.score_team_b
        team_b_stats['gc'] += match.score_team_a

        if match.score_team_a > match.score_team_b:
            team_a_stats['pg'] += 1
            team_b_stats['pp'] += 1
            team_a_stats['pts'] += 3
        elif match.score_team_a < match.score_team_b:
            team_b_stats['pg'] += 1
            team_a_stats['pp'] += 1
            team_b_stats['pts'] += 3
        else:
            team_a_stats['pe'] += 1
            team_b_stats['pe'] += 1
            team_a_stats['pts'] += 1
            team_b_stats['pts'] += 1


    table = list(stats.values())
    for item in table:
        item['dg'] = item['gf'] - item['gc']
    table.sort(key=lambda x: (x['pts'], x['dg'], x['gf']), reverse=True)

    return table
            
def get_top_scorers(tournament, limit=5):
    return Player.objects.filter(
        team__groups__tournament=tournament).annotate(
        goals_scored=Count('goal_events', filter=Q(goal_events__match__group__tournament=tournament, goal_events__is_own_goal=False))
    ).filter(goals_scored__gt=0).order_by('-goals_scored')[:limit]
        
        
def get_best_goalkeepers(tournament):
    teams = Team.objects.filter(groups__tournament=tournament).distinct()
    goalkeepers_ranking = []
    
    for team in teams:
        home_goals = team.matches_as_team_a.filter(group__tournament=tournament, status='completed').aggregate(total_goals=Sum('score_team_b'))['total_goals'] or 0
        away_goals = team.matches_as_team_b.filter(group__tournament=tournament, status='completed').aggregate(total_goals=Sum('score_team_a'))['total_goals'] or 0
        total_matches_home_played = team.matches_as_team_a.filter(group__tournament=tournament, status='completed').count()
        total_matches_away_played = team.matches_as_team_b.filter(group__tournament=tournament, status='completed').count()
        total_matches_played = total_matches_home_played + total_matches_away_played
        total_goals_conceded = home_goals + away_goals
        goalkeper = team.players.filter(is_goalkeeper=True).first()
        
        goalkeepers_ranking.append({
            'team': team,  
            'goalkeeper': goalkeper,
            'goals_conceded': total_goals_conceded,
            'matches_played': total_matches_played,
            'average_goals_conceded': total_goals_conceded / total_matches_played if total_matches_played > 0 else 0
        })
    
    goalkeepers_ranking.sort(key=lambda x: (x['average_goals_conceded'], -x['matches_played']))
    return goalkeepers_ranking


def generate_fixture_pdf(tournament, group_matches, semifinal_matches, final_matches):
    import io
    from django.utils import timezone
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=f"Fixture - {tournament.name if tournament else 'Torneo'}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        textColor=colors.HexColor('#1E1035'),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        'CustomSubtitle',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor('#555555'),
        spaceAfter=14,
    )
    section_style = ParagraphStyle(
        'SectionTitle',
        parent=styles['Heading2'],
        fontSize=13,
        textColor=colors.HexColor('#6A26CD'),
        spaceBefore=10,
        spaceAfter=6,
    )
    cell_style = ParagraphStyle(
        'CellText',
        parent=styles['Normal'],
        fontSize=9,
        leading=11,
    )

    elements = []
    tournament_name = tournament.name if tournament else "Torneo"
    now_str = timezone.localtime(timezone.now()).strftime("%d/%m/%Y %H:%M")

    elements.append(Paragraph(f"Calendario y Resultados (Fixture) - {tournament_name}", title_style))
    elements.append(Paragraph(f"Generado el {now_str}", subtitle_style))

    sections = [
        ("Fase de Grupos", group_matches),
        ("Semifinales", semifinal_matches),
        ("Gran Final", final_matches),
    ]

    for section_title, matches_qs in sections:
        elements.append(Paragraph(section_title, section_style))
        matches_list = list(matches_qs)

        if not matches_list:
            elements.append(Paragraph("No hay partidos registrados en esta fase.", styles['Italic']))
            elements.append(Spacer(1, 4 * mm))
            continue

        data = [["Fecha / Hora", "Grupo / Fase", "Equipo Local", "Resultado", "Equipo Visitante", "Sede", "Estado"]]
        for m in matches_list:
            date_str = timezone.localtime(m.date).strftime("%d/%m/%Y %H:%M") if m.date else "-"
            fase_str = m.group.name if (m.fase == 'group' and m.group) else m.get_fase_display()
            score_str = "VS" if m.status == 'scheduled' else f"{m.score_team_a} - {m.score_team_b}"
            venue_str = m.venue.name if m.venue else "-"
            status_str = m.get_status_display()

            data.append([
                date_str,
                Paragraph(fase_str, cell_style),
                Paragraph(m.team_a.name, cell_style),
                score_str,
                Paragraph(m.team_b.name, cell_style),
                Paragraph(venue_str, cell_style),
                status_str,
            ])

        table = Table(data, colWidths=[28 * mm, 25 * mm, 38 * mm, 20 * mm, 38 * mm, 20 * mm, 21 * mm], repeatRows=1)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#6A26CD')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('FONTNAME', (3, 1), (3, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 1), (-1, -1), 8.5),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F7F4FE')]),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        elements.append(table)
        elements.append(Spacer(1, 5 * mm))

    doc.build(elements)
    buffer.seek(0)
    return buffer


def generate_players_pdf(tournament, teams):
    import io
    from django.utils import timezone
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=f"Plantillas - {tournament.name if tournament else 'Torneo'}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        textColor=colors.HexColor('#1E1035'),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        'CustomSubtitle',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor('#555555'),
        spaceAfter=14,
    )
    team_title_style = ParagraphStyle(
        'TeamTitle',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=colors.HexColor('#6A26CD'),
        spaceBefore=6,
        spaceAfter=4,
    )

    elements = []
    tournament_name = tournament.name if tournament else "Torneo"
    now_str = timezone.localtime(timezone.now()).strftime("%d/%m/%Y %H:%M")

    elements.append(Paragraph(f"Plantillas Oficiales de Jugadores - {tournament_name}", title_style))
    elements.append(Paragraph(f"Generado el {now_str}", subtitle_style))

    teams_list = list(teams)
    if not teams_list:
        elements.append(Paragraph("No hay equipos ni jugadores registrados en este torneo.", styles['Italic']))
    else:
        for team in teams_list:
            block = []
            uniform_info = f" (Uniforme: {team.shirt_color.capitalize()})" if team.shirt_color else ""
            players = list(team.players.all())
            block.append(Paragraph(f"{team.name}{uniform_info} — {len(players)} jugador(es)", team_title_style))

            if players:
                data = [["#", "Nombre Completo", "Posición", "Rol", "Asistencia"]]
                for p in players:
                    rol_str = "Capitán (C)" if p.is_captain else "-"
                    asistencia_str = "Presente" if p.is_present else "[   ]"
                    data.append([
                        str(p.number),
                        f"{p.name} {p.last_name}",
                        p.get_position_display(),
                        rol_str,
                        asistencia_str,
                    ])

                table = Table(data, colWidths=[16 * mm, 74 * mm, 40 * mm, 30 * mm, 30 * mm], repeatRows=1)
                table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1E1035')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 9),
                    ('ALIGN', (0, 0), (0, -1), 'CENTER'),
                    ('ALIGN', (2, 0), (-1, -1), 'CENTER'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 1), (-1, -1), 9),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F7F4FE')]),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
                    ('TOPPADDING', (0, 0), (-1, -1), 4),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                ]))
                block.append(table)
            else:
                block.append(Paragraph("Sin jugadores registrados.", styles['Italic']))

            block.append(Spacer(1, 6 * mm))
            elements.append(KeepTogether(block))

    doc.build(elements)
    buffer.seek(0)
    return buffer
        
  