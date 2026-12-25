import pytest

from dicognito.randomizer import Randomizer


def test_to_int_is_hmac_sha256_keyed_by_the_seed():
    # RFC 4231, test case 2
    expected = 0x5BDCC146BF60754E6A042426089575C75A003F089D2739839DEC58B964EC3843

    assert Randomizer("Jefe").to_int("what do ya want for nothing?") == expected


def test_seed_and_value_pairs_with_equal_concatenations_give_different_integers():
    assert Randomizer("ab").to_int("c") != Randomizer("a").to_int("bc")


@pytest.mark.parametrize("suprema", [(0,), (-3,), (10, 0), (-2, -3)])
def test_supremum_less_than_one_is_rejected(suprema: tuple[int, ...]) -> None:
    with pytest.raises(ValueError, match="at least 1"):
        Randomizer("seed").get_ints_from_ranges("value", *suprema)


def test_supremum_of_one_gives_zero():
    assert list(Randomizer("seed").get_ints_from_ranges("value", 1)) == [0]


@pytest.mark.parametrize("suprema", [(2**192,), (2**96, 2**96)])
def test_largest_product_of_suprema_is_accepted(suprema: tuple[int, ...]) -> None:
    ints = Randomizer("seed").get_ints_from_ranges("value", *suprema)

    assert len(ints) == len(suprema)
    assert all(0 <= i < supremum for i, supremum in zip(ints, suprema, strict=True))


@pytest.mark.parametrize("suprema", [(2**192 + 1,), (2**96, 2**96 + 1)])
def test_too_large_product_of_suprema_is_rejected(suprema: tuple[int, ...]) -> None:
    with pytest.raises(ValueError, match="product"):
        Randomizer("seed").get_ints_from_ranges("value", *suprema)
