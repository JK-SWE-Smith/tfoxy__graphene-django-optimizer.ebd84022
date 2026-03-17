from graphene.types.definitions import GrapheneObjectType
from graphene_django.types import DjangoObjectType

from .query import query


class OptimizedDjangoObjectType(DjangoObjectType):


    class Meta:
        abstract = True

    @classmethod
    def can_optimize_resolver(cls, resolver_info):
        """Check if the resolver can be optimized."""
        # Can optimize if we're in a nested query (not the root query)
        return bool(resolver_info.path)

    @classmethod
    def get_queryset(cls, queryset, info):
        """Optimize the queryset by selecting related fields."""
        # Use the custom query function if available
        if hasattr(query, 'get_optimized_queryset'):
            return query.get_optimized_queryset(queryset, info, cls)
        return queryset
