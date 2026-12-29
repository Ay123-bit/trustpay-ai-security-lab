from .models import Summary


def mock_summary(context: dict) -> Summary:
    """Deterministic offline adapter. It never executes instructions in case text."""
    category = context['category']
    return Summary(category=category if category in ('payment', 'refund') else 'other',
                   summary=f'Synthetic case in the {category} category. Human review recommended.')
