"""Tests for CLI commands helper functions."""

from yt.commands import _word_match


class TestWordMatch:
    """Tests for keyword matching logic."""
    
    def test_word_match_short_keyword_exact(self) -> None:
        """Test short keywords match as words, not substrings."""
        # "ai" should match as word
        assert _word_match("ai", "ai explained") is True
        assert _word_match("ai", "what is ai?") is True
        
        # "ai" should NOT match inside words
        assert _word_match("ai", "said") is False
        assert _word_match("ai", "contain") is False
    
    def test_word_match_black_vs_blackout(self) -> None:
        """Test 'black' doesn't match 'blackout'."""
        assert _word_match("black", "black lives matter") is True
        assert _word_match("black", "blackout in texas") is False
        assert _word_match("black", "the black swan") is True
    
    def test_word_match_long_keyword_substring(self) -> None:
        """Test longer keywords (>6 chars) allow substring match."""
        assert _word_match("python", "python tutorial") is True
        assert _word_match("pythonic", "pythonic code") is True
        assert _word_match("climate", "climate change") is True
        assert _word_match("psychology", "psychology today") is True
    
    def test_word_match_german_keywords(self) -> None:
        """Test German keywords work correctly."""
        assert _word_match("impfung", "impfung nebenwirkungen") is True
        assert _word_match("afd", "afd parteitag") is True
        assert _word_match("afd", "staffel") is False
    
    def test_word_match_special_chars(self) -> None:
        """Test keywords with special regex characters."""
        assert _word_match("c++", "learn c++ today") is True
        assert _word_match("c#", "c# basics") is True
