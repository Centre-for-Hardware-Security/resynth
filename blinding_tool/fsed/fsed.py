#!/usr/bin/env python
# -*- coding: utf-8 -*-

'''
fsed.py
(c) Will Roberts  12 December, 2015

Main module for the ``fsed`` command line utility.
'''

from __future__ import absolute_import, print_function, unicode_literals
from fsed.utils import open_file
import click
import fsed.ahocorasick
import logging
import re
import sys
import gzip

logging.basicConfig(format='%(asctime)s %(levelname)s: %(message)s',
                    stream=sys.stderr, level=logging.INFO)
LOGGER = logging.getLogger(__name__)

class Fsed:
    def set_log_level(self, verbose, quiet):
        '''
        Ses the logging level of the script based on command line options.

        Arguments:
        - `verbose`:
        - `quiet`:
        '''
        if quiet:
            verbose = -1
        if verbose < 0:
            verbose = logging.CRITICAL
        elif verbose == 0:
            verbose = logging.WARNING
        elif verbose == 1:
            verbose = logging.INFO
        elif 1 < verbose:
            verbose = logging.DEBUG
        LOGGER.setLevel(verbose)

    def detect_pattern_format(self, pattern_filename, encoding, on_word_boundaries):
        '''
        Automatically detects the pattern file format, and determines
        whether the Aho-Corasick string matching should pay attention to
        word boundaries or not.

        Arguments:
        - `pattern_filename`:
        - `encoding`:
        - `on_word_boundaries`:
        '''
        tsv = True
        boundaries = on_word_boundaries
        with open_file(pattern_filename) as input_file:
            for line in input_file:
                line = line.decode(encoding)
                if line.count('\t') != 1:
                    tsv = False
                if '\\b' in line:
                    boundaries = True
                if boundaries and not tsv:
                    break
        return tsv, boundaries

    def sub_escapes(self, sval):
        '''
        Process escaped characters in ``sval``.

        Arguments:
        - `sval`:
        '''
        sval = sval.replace('\\a', '\a')
        sval = sval.replace('\\b', '\x00')
        sval = sval.replace('\\f', '\f')
        sval = sval.replace('\\n', '\n')
        sval = sval.replace('\\r', '\r')
        sval = sval.replace('\\t', '\t')
        sval = sval.replace('\\v', '\v')
        sval = sval.replace('\\\\', '\\')
        return sval

    def build_trie(self, pattern_filename, pattern_format, encoding, on_word_boundaries):
        '''
        Constructs a finite state machine for performing string rewriting.

        Arguments:
        - `pattern_filename`:
        - `pattern_format`:
        - `encoding`:
        - `on_word_boundaries`:
        '''
        boundaries = on_word_boundaries
        if pattern_format == 'auto' or not on_word_boundaries:
            tsv, boundaries = detect_pattern_format(pattern_filename, encoding,
                                                    on_word_boundaries)
        if pattern_format == 'auto':
            if tsv:
                pattern_format = 'tsv'
            else:
                pattern_format = 'sed'
        trie = fsed.ahocorasick.AhoCorasickTrie()
        num_candidates = 0
        with open_file(pattern_filename) as pattern_file:
            for lineno, line in enumerate(pattern_file):
                line = line.decode(encoding).rstrip('\n')
                if not line.strip():
                    continue
                # decode the line
                if pattern_format == 'tsv':
                    fields = line.split('\t')
                    if len(fields) != 2:
                        LOGGER.warning(('skipping line {} of pattern file (not '
                                        'in tab-separated format): {}').format(lineno, line))
                        continue
                    before, after = fields
                elif pattern_format == 'sed':
                    before = after = None
                    line = line.lstrip()
                    if line[0] == 's':
                        delim = line[1]
                        # delim might be a regex special character;
                        # escape it if necessary
                        if delim in '.^$*+?[](){}|\\':
                            delim = '\\' + delim
                        fields = re.split(r'(?<!\\){}'.format(delim), line)
                        if len(fields) == 4:
                            before, after = fields[1], fields[2]
                            before = re.sub(r'(?<!\\)\\{}'.format(delim), delim, before)
                            after = re.sub(r'(?<!\\)\\{}'.format(delim), delim, after)
                    if before is None or after is None:
                        LOGGER.warning(('skipping line {} of pattern file (not '
                                        'in sed format): {}').format(lineno, line))
                        continue
                num_candidates += 1
                if on_word_boundaries and before != before.strip():
                    LOGGER.warning(('before pattern on line {} padded whitespace; '
                                    'this may interact strangely with the --words '
                                    'option: {}').format(lineno, line))
                before = sub_escapes(before)
                after = sub_escapes(after)
                if boundaries:
                    before = fsed.ahocorasick.boundary_transform(before, on_word_boundaries)
                trie[before] = after
        LOGGER.info('{} patterns loaded from {}'.format(num_candidates,
                                                        pattern_filename))
        return trie, boundaries

    # Construct the trie data structure using an inputted dictionary of gate/net name and obfuscation values
    # Added by Kevin Xu
    def build_trie_dict(self, gate_names):
        trie = fsed.ahocorasick.AhoCorasickTrie()
        for key, value in gate_names.items():
            trie[key] = value
        return trie, None

    def warn_prefix_values(self, trie):
        '''
        Prints warning messages for every node that has both a value and a
        longest_prefix.
        '''
        for current, _parent in trie.dfs():
            if current.has_value and current.longest_prefix is not None:
                LOGGER.warn(('pattern {} (value {}) is a superstring of pattern '
                            '{} (value {}) and will never be matched').format(
                                current.prefix, current.value,
                                current.longest_prefix.prefix, current.longest_prefix.value))

    def rewrite_str_with_trie(self, sval, trie, boundaries = False, slow = False, line_no = 100):
        '''
        Rewrites a string using the given trie object.

        Arguments:
        - `sval`:
        - `trie`:
        - `boundaries`:
        - `slow`:
        '''
        if boundaries:
            sval = fsed.ahocorasick.boundary_transform(sval)
        if slow:
            sval = trie.replace(sval)
        else:
            sval = trie.greedy_replace(sval, line_no)
        if boundaries:
            sval = ''.join(fsed.ahocorasick.boundary_untransform(sval))
        return sval

    def replace_gates(self, output_filename, netlist_file, replace_names, gate_names, rewrite_depth, slow, verbose, quiet, write_gzip):
        '''
        Search and replace on INPUT_FILE(s) (or standard input), with
        matching on fixed strings.
        '''
        self.set_log_level(verbose, quiet)

        by_line = True # TODO: implement non-line-based rewriting

        # build trie machine for matching
        trie, boundaries = self.build_trie_dict(replace_names) # For the dict that handles edge cases, run on the entire netlist first because it can handle most situations
        trie_raw, boundaries_raw = self.build_trie_dict(gate_names) # For the dict that holds the actual gate and net names (use it only for a few lines because of possible overlap conflict)
        # trie, boundaries = build_trie(pattern_filename, pattern_format, encoding, words)
        
        encoding = 'utf-8'

        LOGGER.info('writing to {}'.format(output_filename))
        # (Blunt method) Save results into compressed gzip file format if user specified, or otherwise save into a normal Verilog file 
        if (write_gzip == True):
            with gzip.open(output_filename, 'wb') as output_file:
                # LOGGER.info('reading {}'.format(input_filename))
                    
                if by_line:
                    num_lines = 0

                module_def_reached = False

                for line in netlist_file:
                    line = line.decode(encoding).rstrip('\n')
                    line = f"{line} "
                    
                    if (len(line.strip()) == 0):
                        continue
                    
                    line = self.rewrite_str_with_trie(line, trie, boundaries, slow, num_lines)

                    output_file.write((line + '\n').encode(encoding))
                        
                    num_lines += 1
                    # LOGGER.info('{} lines written'.format(num_lines))        
        else:
            with open_file(output_filename, 'wb') as output_file:
                # LOGGER.info('reading {}'.format(input_filename))
                    
                if by_line:
                    num_lines = 0

                module_def_reached = False

                for line in netlist_file:
                    line = line.decode(encoding).rstrip('\n')
                    
                    if (len(line.strip()) == 0):
                        continue
                    
                    line = self.rewrite_str_with_trie(line, trie, boundaries, slow, num_lines)

                    output_file.write((line + '\n').encode(encoding))
                        
                    num_lines += 1
                    # LOGGER.info('{} lines written'.format(num_lines))  