from dicognito.randomizer import Randomizer


def test_to_int_is_hmac_sha256_keyed_by_the_seed():
    # RFC 4231, test case 2
    expected = 0x5BDCC146BF60754E6A042426089575C75A003F089D2739839DEC58B964EC3843

    assert Randomizer("Jefe").to_int("what do ya want for nothing?") == expected


def test_seed_and_value_pairs_with_equal_concatenations_give_different_integers():
    assert Randomizer("ab").to_int("c") != Randomizer("a").to_int("bc")
