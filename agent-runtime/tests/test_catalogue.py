"""The service catalogue check: which systems / error codes does a request name?"""

from state_machine.catalogue import named_systems


def test_names_systems_and_error_codes():
    assert named_systems("PartnerNet callbacks fail with KP-4012") == ["PartnerNet", "KP-4012"]
    assert named_systems("large callbacks get HTTP 502 at the ingress") == ["HTTP 502"]


def test_hyphen_space_and_case_do_not_matter():
    assert named_systems("the Callback Worker keeps crashing") == ["callback-worker"]
    assert named_systems("REDIS is down") == ["Redis"]


def test_aliases_map_to_the_catalogue_name():
    assert named_systems("the sweeper did not run") == ["pending-sweeper"]
    assert named_systems("replica lag is high") == ["read replica"]


def test_whole_words_only():
    assert named_systems("we need redistribution of load") == []      # 'redis' inside another word
    assert named_systems("Something is broken, fix it") == []
