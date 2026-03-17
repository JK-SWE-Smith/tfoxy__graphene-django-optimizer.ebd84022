from .hints import OptimizationHints


def resolver_hints(*args, **kwargs):
    optimization_hints = OptimizationHints(*args, **kwargs)

    def apply_resolver_hints(resolver):
        """Apply optimization hints to the resolver"""
        # Get all hint attributes from optimization_hints
        hints = vars(optimization_hints)
    
        # Apply each hint to the resolver if the resolver has the corresponding attribute
        for hint_name, hint_value in hints.items():
            if hasattr(resolver, hint_name):
                setattr(resolver, hint_name, hint_value)
    
        return resolver

    return apply_resolver_hints
